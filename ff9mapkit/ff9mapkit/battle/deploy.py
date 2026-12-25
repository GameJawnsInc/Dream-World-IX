"""Reversibly deploy a battle.toml (a custom battle map / minted scene) into a live mod folder.

The package home of what ``tools/deploy_battle.py`` used to do inline, so an INSTALLED copy (no repo
``tools/``) can deploy a battle too: ``ff9mapkit battle-deploy`` and the Workspace's Deploy battle map call
:func:`deploy_battle` with the per-user cache dirs; the repo script is a thin shim that passes the MAIN
repo's ``backups/`` + ``tools/scroll_out/`` and the worktree's ``.ff9deploy.toml`` folder pin.

It builds into a temp mod, then copies EVERY emitted file (the FBX/textures slot AND -- for a tier-c MINT --
the raw16/raw17 scene assets, per-lang battle eb + .mes, and the static INB) into the live mod folder,
backing up anything it overwrites. It splices any BattleScene / BattleBackground patch lines and writes a
revert script.

``trigger_field``: also repoint that field's deployed encounter (SetRandomBattles) at the minted scene_id
so you can immediately fight it (reversible). The field must already be deployed with an encounter.

A pure FBX/texture override needs NO relaunch. A MINT (new BattleScene id), a BattlePatch line, or a mod folder
that this deploy puts into the game's mod list (:mod:`ff9mapkit.modlist`) needs ONE relaunch: the game reads all
three only when it starts.

The body is ONE linear function on purpose, in the order the old script ran: the lock-discipline fences
(test_folder_lock, test_patchfile_locks, test_deploy_field_script) read its source and pin that the folder
lock is entered before the first mutation and released after the last locked patch write.
"""
from __future__ import annotations

import contextlib
import datetime
import shutil
import tempfile
from pathlib import Path

# The kit root (the folder holding the ``ff9mapkit`` package) -- the revert script puts it on sys.path so its
# BattlePatch fragment imports this package even when run by an interpreter that has no install of it. In a
# checkout this is ``<repo>/ff9mapkit``, exactly what the repo script interpolated before the move.
KIT = str(Path(__file__).resolve().parents[2])


class BattleDeployError(RuntimeError):
    """A deploy that stopped on purpose (a held lock, an encounter it cannot repoint). Its message is the
    whole report for the user; the CLI prints it to stderr and exits 2."""


def _repoint_encounter(eb: bytes, new_id: int) -> bytes:
    """Repoint a field eb's SetRandomBattles(1, X,X,X,X) -> (1, new,new,new,new). Detects the current X by
    scanning for the ENCSCENE op with 4 equal scene words; returns the patched bytes (or raises)."""
    from ..eb import opcodes
    for x in range(0, 65536):
        old = opcodes.set_random_battles(1, x, x, x, x)
        if eb.count(old) == 1:
            return eb.replace(old, opcodes.set_random_battles(1, new_id, new_id, new_id, new_id))
    raise BattleDeployError("could not find a unique SetRandomBattles(1, X,X,X,X) in the field eb to repoint "
                            "(set your field.toml [encounter] scene manually instead)")


def folder_for(battle, mod_folder=None, *, game=None) -> tuple:
    """``(the mod folder that this battle goes into, why)``. A folder that somebody named is taken as it is. Without one it
    goes where the game takes the battle from now; a battle that the game doesn't have yet goes to the rooms of the campaign
    that lists it; any other goes into the shared folder. ``why`` is ``""`` unless that is another folder than the shared one."""
    from ..campaignbattles import campaign_of
    from ..config import DEFAULT_MOD_FOLDER, ConfigError, find_game_path
    from ..deploystack import same_rooms
    from .build import BattleProject
    if mod_folder:
        return str(mod_folder), ""
    proj, plan = BattleProject.load(battle), (campaign_of(battle) or (None,))[0]
    have = []
    if proj.is_mint and isinstance(proj.scene_id, int):
        have.append(({proj.scene_id: ("BattleScene", proj.scene_name)}, f"the game takes {proj.scene_name} from"))
    if plan is not None:
        have.append(({m.new_id: ("FieldScene", m.name, *m.was) for m in plan.members},
                     f"the game has the rooms of '{plan.name}', which this battle belongs to, in"))
    try:
        root = find_game_path(game)
    except ConfigError:                                      # the deploy says that itself
        return DEFAULT_MOD_FOLDER, ""
    for registered, why in have:
        if there := same_rooms(root, "", registered):        # every folder of the list, the highest first
            folder = max(there, key=lambda s: len(s.rooms)).other_folder
            return folder, "" if folder == DEFAULT_MOD_FOLDER else f"{why} '{folder}', so that is where this goes."
    return DEFAULT_MOD_FOLDER, ""


def deploy_battle(battle, *, mod_folder: "str | None", backups_dir, reverts_dir, trigger_field: int | None = None,
                  game=None, no_mod_list: bool = False) -> dict:
    """Build ``battle`` (a battle.toml path) and deploy it reversibly into ``<game>/<mod_folder>``; None = the folder that
    :func:`folder_for` finds.

    ``backups_dir`` holds the pre-deploy copies, ``reverts_dir`` the ``revert_battle_<BBG>.py`` it writes (both
    created if missing). ``no_mod_list`` = keep out of the game's mod list. The report goes to stdout. Returns
    ``{"bbg", "scene_id", "mod_folder", "revert", "relaunch", "created", "overwritten"}``; raises :class:`BattleDeployError` when it
    stops on purpose."""
    from ..config import LANGS, ModLayout, find_game_path
    from ..battle.build import BattleProject, build_battle_mod
    from ..fsutil import FileLockTimeout, atomic_write_text, locked_mod_folder, locked_sidecar
    from .. import modlist
    from . import battlepatch as _bp

    proj = BattleProject.load(battle)
    BBG = proj.bbg
    MOD, _why = folder_for(battle, mod_folder, game=game)
    if _why:
        print(f"note: {_why}")
    OUT = Path(reverts_dir)
    OUT.mkdir(parents=True, exist_ok=True)
    BK = Path(backups_dir)
    BK.mkdir(parents=True, exist_ok=True)              # gitignored -- absent in a fresh clone
    STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

    # build into a temp mod
    tmp = Path(tempfile.mkdtemp(prefix="deploybattle_"))
    stage_root = tmp / "mod"
    _folder_lock = contextlib.ExitStack()
    try:
        info = build_battle_mod([proj], stage_root, mod_name=MOD)
        live_root = find_game_path(game) / MOD
        # FOLDER LOCK (M8, two-level: folder THEN sidecar): hold <game>/<MOD>.ff9lock -- OUTSIDE the folder --
        # across the whole live-mutation section (asset copies through the trigger-field repoint), same
        # contract as tools/deploy_field.py: a wholesale campaign/journey install cannot hold a sidecar inside
        # a tree it deletes, so without this lock these writes could land between its snapshot and rmtree and
        # be silently destroyed.
        try:
            _folder_lock.enter_context(locked_mod_folder(live_root))
        except FileLockTimeout as _lke:
            raise BattleDeployError(
                f"!! {_lke}\n"
                f"!! NOT deploying into {live_root} -- a wholesale campaign/journey install (or another "
                f"deploy/revert's live-mutation section) holds the folder lock. Nothing was touched; re-run "
                f"this deploy once the other operation finishes.") from None
        live = ModLayout(live_root)

        # optional: repoint a trigger field's encounter at the minted scene. Worked out in memory BEFORE the
        # first live write: a field whose encounter cannot be repointed used to stop the deploy after the
        # assets and the DictionaryPatch line had landed, with no revert script written to take them out.
        trigger_name, trigger_ebs = None, []
        if trigger_field is not None and proj.is_mint:
            for ln in (live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines()
                       if live.dictionary_patch.exists() else []):
                p = ln.split()
                if p[:1] == ["FieldScene"] and p[1:2] == [str(trigger_field)]:
                    trigger_name = p[4] if len(p) > 4 else None
            if not trigger_name:
                print(f"warning: field {trigger_field} not found in DictionaryPatch; skipping trigger wiring")
            else:
                for lang in LANGS:
                    for ebp in [live.root / "StreamingAssets" / "Assets" / "Resources" / "CommonAsset"
                                / "EventEngine" / "EventBinary" / "Field" / lang / f"EVT_{trigger_name}.eb.bytes",
                                live.eb_path(lang, f"EVT_{trigger_name}.eb.bytes")]:
                        if ebp.exists():
                            try:
                                trigger_ebs.append((ebp, _repoint_encounter(ebp.read_bytes(), int(proj.scene_id))))
                            except BattleDeployError as _te:
                                raise BattleDeployError(f"!! field {trigger_field} ({trigger_name}): {_te}\n"
                                                        f"!! NOT deploying. Nothing was touched.") from None
                            break

        fresh_folder = modlist.nothing_in(live_root)
        live_root.mkdir(parents=True, exist_ok=True)
        bk_dir = BK / f"battle_predeploy.{STAMP}"     # holds the pre-deploy copy of any file we overwrite

        # copy every emitted file into live, backing up overwrites; track created vs overwritten for the revert
        created, overwritten = [], []
        for abs_src in info["written"]:
            rel = Path(abs_src).relative_to(stage_root)
            dst = live_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                bdst = bk_dir / rel
                bdst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dst, bdst)
                overwritten.append(str(rel))
            else:
                created.append(str(rel))
            shutil.copyfile(abs_src, dst)
        print(f"deployed {BBG}{' + minted scene ' + str(proj.scene_id) if proj.is_mint else ''} -> {MOD} "
              f"({len(created)} new, {len(overwritten)} replaced)")

        # splice patch lines reversibly (filter a prior same-BBG / same-scene line, then append)
        relaunch = False
        dp_revert_code = ""
        if info["dictionary"]:
            # LOCKED read->merge->write: hold <DictionaryPatch>.lock across the whole window (same lock as
            # deploy_field and the generated reverts). Two unserialised rewrites into ONE folder silently drop
            # whichever lines the other read past -- a lost FieldScene/BattleScene line is the null-.eb black
            # screen. A lock TIMEOUT aborts LOUDLY below rather than proceeding unlocked.
            try:
                with locked_sidecar(live.dictionary_patch):
                    if live.dictionary_patch.exists():
                        shutil.copyfile(live.dictionary_patch, BK / f"DictionaryPatch.txt.preBATTLE.{STAMP}")
                        cur = [ln for ln in live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines()
                               if ln.strip()]
                    else:
                        cur = []
                    sid = str(proj.scene_id) if proj.is_mint else None
                    # NOTE: this filter is LINE-SHAPE sensitive -- it assumes `BattleScene <id> <NAME> <BBG>`
                    # (BBG in column 4). It predates dictpatch._registration_identity and is deliberately left
                    # alone here; the identity-based filter lives in build_battle_mod, which owns the dist.
                    _dp_gone = [ln for ln in cur if ln.startswith("BattleScene")
                                and (ln.split()[3:4] == [BBG] or ln.split()[1:2] == [sid])]
                    cur = [ln for ln in cur if ln not in _dp_gone]
                    _dp_added = [ln for ln in info["dictionary"] if ln.strip()]
                    cur += info["dictionary"]
                    # SURGICAL revert, like BattlePatch's below: take out the lines this deploy added and put
                    # back the ones it replaced, leaving every line another deploy has written since. The revert
                    # used to leave the minted BattleScene line registered and only SAY to restore a backup.
                    dp_revert_code = (
                        '\nfrom ff9mapkit.fsutil import atomic_write_text as _dawt, locked_sidecar as _dlsc'
                        '\n_dpl = LIVE/"DictionaryPatch.txt"'
                        f'\n_DP_ADDED = {_dp_added!r}\n_DP_GONE = {_dp_gone!r}'
                        '\nif _dpl.exists():'
                        '\n    with _dlsc(_dpl):'
                        '\n        _dc = [l for l in _dpl.read_text(encoding="utf-8-sig").splitlines()'
                        '\n               if l.strip() and l not in _DP_ADDED]'
                        '\n        _dc += [l for l in _DP_GONE if l not in _dc]'
                        '\n        _dawt(_dpl, "\\n".join(_dc) + "\\n" if _dc else "", newline="\\n")')
                    # ATOMIC: a half-written DictionaryPatch unregisters every field/battle in the folder at launch
                    atomic_write_text(live.dictionary_patch, "\n".join(cur) + "\n", newline="\n")
            except FileLockTimeout as _lke:
                raise BattleDeployError(
                    f"!! {_lke}\n"
                    f"!! NOT splicing the BattleScene registration into {live.dictionary_patch} -- the battle "
                    f"assets are copied but UNREGISTERED. Re-run this deploy once the other writer finishes."
                ) from None
            relaunch = True

        # BattlePatch: SPLICE under this battle's `//` sentinel markers instead of appending. Appending
        # blindly left two copies of a battle's block after two deploys, with no way to REMOVE one once the
        # toml stopped emitting it. merge_battle_patch replaces our own block, preserves every other line (a
        # co-deployed field's block under `field <id>` markers, another battle's, a stacked worktree's), and is
        # idempotent. BattlePatch is parsed once at startup -> a change needs a RELAUNCH.
        _bp_owner = _bp.battle_owner(BBG, proj.scene_id if proj.is_mint else None)
        bp_revert_code = ""
        # LOCKED read->merge->write: hold <BattlePatch>.lock across the whole window. merge_battle_patch is
        # non-clobbering only against what it READ. The has_block trigger reads the live text, so the lock
        # spans it too. Trigger on the EXACT begin marker, never a substring: a bare battle_owner token is a
        # PREFIX of the same battle's with-scene token, so a substring test armed on a block this deploy does
        # not own.
        try:
            with locked_sidecar(live.battle_patch):
                _live_bp_text = (live.battle_patch.read_text(encoding="utf-8-sig")
                                 if live.battle_patch.exists() else "")
                if info["battle_patch"] or _bp.has_block(_live_bp_text, _bp_owner):
                    if live.battle_patch.exists():
                        shutil.copyfile(live.battle_patch, BK / f"BattlePatch.txt.preBATTLE.{STAMP}")
                    _merged = _bp.merge_battle_patch(_live_bp_text, info["battle_patch"], _bp_owner)
                    if _merged:
                        atomic_write_text(live.battle_patch, _merged, newline="\n")
                    elif live.battle_patch.exists():      # our last block went away and nothing else owns it
                        live.battle_patch.unlink()
                    # SURGICAL revert (battlepatch.revert_splice): restore OUR pre-deploy block into the file as
                    # it stands AT REVERT TIME -- a snapshot restore re-clobbered every block another deploy
                    # spliced in between. The backup path is interpolated ABSOLUTE at generation time so the two
                    # can never disagree. LOCKED like the deploy-side splice (the fragment re-mkdirs LIVE first
                    # -- a campaign wipe may have removed the folder, and the lock sidecar needs it); a timeout
                    # PROPAGATES and fails the revert loudly.
                    bp_revert_code = (
                        '\nfrom ff9mapkit.battle import battlepatch as _bpm'
                        '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
                        f'\n_bpb = Path({str(BK / f"BattlePatch.txt.preBATTLE.{STAMP}")!r})'
                        '\n_bpl = LIVE/"BattlePatch.txt"'
                        '\n_bpl.parent.mkdir(parents=True, exist_ok=True)'
                        '\nwith _lsc(_bpl):'
                        '\n    _bpn = _bpm.revert_splice(_bpl.read_text(encoding="utf-8") if _bpl.exists() else "",'
                        f'\n                             _bpb.read_text(encoding="utf-8") if _bpb.exists() else "", {_bp_owner!r})'
                        '\n    if _bpn: _awt(_bpl, _bpn, newline="\\n")'
                        '\n    elif _bpl.exists(): _bpl.unlink()')
                    if info["battle_patch"]:
                        relaunch = True
        except FileLockTimeout as _lke:
            raise BattleDeployError(
                f"!! {_lke}\n"
                f"!! NOT splicing the battle-tuning block into {live.battle_patch} -- the battle assets are "
                f"copied but the tuning is NOT applied. Re-run this deploy once the other writer finishes."
            ) from None

        # the trigger field's scripts, repointed above: write them (backed up like any overwrite, so the
        # revert's restore loop handles them)
        if trigger_name:
            for ebp, patched in trigger_ebs:
                rel = ebp.relative_to(live_root)
                bdst = bk_dir / rel
                bdst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ebp, bdst)
                overwritten.append(str(rel))
                ebp.write_bytes(patched)
            print(f"repointed field {trigger_field} ({trigger_name}) encounter -> scene {proj.scene_id} "
                  f"(x{len(trigger_ebs)} langs)")
            relaunch = True
    finally:
        # the last live write is done (or the deploy stopped) -- release the folder lock. The revert below is
        # only WRITTEN here, into the reverts dir; it takes the same lock itself when RUN.
        _folder_lock.close()
        shutil.rmtree(tmp, ignore_errors=True)

    listed = modlist.switch_on(live_root.parent, [MOD], leave=no_mod_list, backups_dir=BK, stamp=STAMP)
    if listed.changes:
        relaunch = True
        print("\n".join(modlist.told(listed)))
    unlist = modlist.undo_code(modlist.record(listed, live_root.parent, shared=True, fresh=fresh_folder),
                               live_root.parent, BK)

    # revert script: delete created files, restore overwritten (incl. any trigger-field ebs) from the backup
    revert = OUT / f"revert_battle_{BBG}.py"
    revert.write_text(
        "#!/usr/bin/env python3\nimport contextlib, shutil, sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {KIT!r})\n"                       # the bp fragment imports ff9mapkit modules
        "from ff9mapkit.fsutil import locked_mod_folder\n"
        f"LIVE = Path(r{str(live_root)!r})\nBK = Path(r{str(bk_dir)!r})\n"
        f"CREATED = {created!r}\nOVERWRITTEN = {overwritten!r}\n"
        # FOLDER LOCK (M8): the whole live-mutation section, same lock the deploy scripts + the wholesale
        # installers hold -- an ExitStack (not a `with`) so the bp fragment splices at column 0 unchanged.
        # A timeout PROPAGATES: the traceback fails this revert loudly rather than mutating unlocked.
        "_fl = contextlib.ExitStack()\n"
        "_fl.enter_context(locked_mod_folder(LIVE))\n"
        "for rel in CREATED:\n"
        "    (LIVE/rel).unlink(missing_ok=True)\n"
        "for rel in OVERWRITTEN:\n"
        "    b = BK/rel\n"
        "    if b.exists(): shutil.copyfile(b, LIVE/rel)\n"
        + dp_revert_code + bp_revert_code +
        "\n_fl.close()\n" + unlist +
        f"\nprint('reverted battle deploy for {BBG}"
        f"{' (incl. its DictionaryPatch lines)' if dp_revert_code else ''}"
        f"{' (incl. its BattlePatch block)' if bp_revert_code else ''}; relaunch FF9.')\n",
        encoding="utf-8", newline="\n")

    for w in info["warnings"]:
        print(f"warning: {w}")
    for ln in info.get("ledger", []):
        print(f"  ledger: {ln}")

    # id-collision guard (the same law tools/deploy_field.py enforces): a BattleScene id ALSO registered by
    # another stacked FolderNames folder collides in the GLOBAL FF9DBAll.EventDB -- one side loads the wrong
    # .eb -> black screen (the 30011 case WAS a FieldScene-vs-BattleScene cross). A loud WARN (not abort): the
    # deploy is reversible and the collision only bites at the next launch. A guard CRASH prints too -- a
    # silently swallowed failure would disable this warning layer forever (a check that cannot fail).
    try:
        from ..deploystack import (check_id_collisions, id_collision_warning, other_battle_maps, same_rooms,
                                   same_rooms_note)
        _regs = {int(p[1]): ("BattleScene", p[2]) for p in map(str.split, info.get("dictionary") or ())
                 if p[:1] == ["BattleScene"] and len(p) > 2 and p[1].isdigit()}
        _same = same_rooms(live_root.parent, MOD, _regs) if _regs else []      # this very battle, in another folder too
        _iw = id_collision_warning(check_id_collisions(live_root.parent, MOD, _regs, same=_same), MOD) if _regs else None
        if _iw:
            print(f"\n  !! {_iw}")
        _over = next((s.other_folder for s in _same if s.relation == "shadows_us"), None)
        _said = (f"'{_over}' has {proj.scene_name} too and stands above '{MOD}' in Memoria.ini, so the game uses the copy in "
                 f"'{_over}'. Deploy the battle there as well: --mod-folder {_over}" if _over else
                 same_rooms_note(_same, MOD) or other_battle_maps(live_root.parent, MOD, live_root, same=_same, only=BBG))
        if _said:
            print("\n  note: " + _said.replace("\n", "\n  note: "))
    except Exception as _ge:  # noqa: BLE001
        print(f"  (id-collision guard unavailable -- fix it, collisions are now UNCHECKED: {_ge})")

    # 3DModel-id guard (the GEO half of the same law): a skin mint's `3DModel <id>` line that another stacked
    # folder ALSO registers collides in the GLOBAL FF9BattleDB.GEO -- a DIFFERENT DB from EventDB, so the
    # guard above cannot see it (and must not: a 3DModel id equal to a foreign FieldScene/BattleScene id is a
    # different DB, NOT a collision). A shared GEO id maps to ONE name -> the wrong model loads in battle.
    try:
        from ..deploystack import check_model_id_collisions, model_id_collision_warning
        _geo_ids = {int(ln.split()[1]) for ln in info.get("dictionary") or ()
                    if ln.split()[:1] == ["3DModel"] and ln.split()[1].lstrip("-").isdigit()}
        if _geo_ids:
            _mw = model_id_collision_warning(check_model_id_collisions(live_root.parent, MOD, _geo_ids), MOD)
            if _mw:
                print(f"\n  !! {_mw}")
    except Exception as _ge:  # noqa: BLE001
        print(f"  (3DModel-id guard unavailable -- fix it, model-id collisions are now UNCHECKED: {_ge})")

    print(f"revert: py {revert}")
    if listed.problem:
        print("\n".join(modlist.by_hand(listed)))
    print("Relaunch the game (it reads its mod list, DictionaryPatch and BattlePatch only when it starts)."
          if relaunch or listed.problem else "No relaunch needed (the FBX + textures are read at battle start).")
    if proj.is_mint and trigger_field is None:
        from ..campaignbattles import campaign_of, started_by
        by = started_by(*mine[:2], proj.scene_id) if (mine := campaign_of(battle)) else []
        print(f"Started by {', '.join(by)}." if by else
              f"Trigger: set a field's [encounter] scene = {proj.scene_id}, or re-run with --trigger-field N.")
    return {"bbg": BBG, "scene_id": proj.scene_id if proj.is_mint else None, "mod_folder": MOD, "revert": revert,
            "relaunch": relaunch, "created": created, "overwritten": overwritten}
