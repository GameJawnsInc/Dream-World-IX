"""The per-id field deploy into a SHARED mod folder -- the package home of ``tools/deploy_field.py``'s algorithm.

``deploy.deploy_field`` (the ``ff9mapkit deploy`` verb without ``--id``) installs ONE field into a folder it OWNS
and replaces that folder wholesale. This module is the other install, the dev loop's: build ONE field.toml, then
MERGE it into a mod folder that other fields, battles and sessions share -- surgically, by id, so everything else
in the folder keeps its registration. It is what ``tools/deploy_field.py`` did inline for years; the script is now
a thin shim over :func:`deploy_field_at_id` (it keeps the dev-loop levers: the ``.ff9deploy.toml`` pin, the
``--id`` nag, the main-repo ``backups/`` + ``tools/scroll_out/``), and an INSTALLED copy reaches the same deploy
through ``ff9mapkit deploy --id N`` and the Workspace's Build tab, with its backups and reverts in the per-user
cache (:func:`provision.deploy_dirs`).

What the merge does that ``build_mod``'s wholesale output cannot (studies/deploy-field-promotion/PLAN.md):
  * reverts THIS id's prior deploy first (its own ``revert_deploy_<id>.py``), only after a SUCCESSFUL build;
  * keeps the copy of the room that a deploy of its whole campaign or journey put there, and its undo puts it back;
  * rewrites DictionaryPatch non-destructively under its sidecar lock (owned lines out, fresh ones in, a loud
    warning for any foreign line that went missing), and merges MusicMetaData's minted song ids;
  * splices BattlePatch / TextPatch under the per-field ``//`` markers and merges the ForkDonorPatch row;
  * backs up every file it replaces create-exclusive under ONE claimed stamp, and generates a SURGICAL revert;
  * recompiles the live Scripts DLL when a live-owned Overload feature would otherwise be dropped;
  * holds the FOLDER lock across the whole live-mutation section (a wholesale installer cannot hold a sidecar
    inside a tree it deletes), and aborts loudly on any lock timeout -- proceeding unlocked is the one wrong answer;
  * switches the folder on in the game's mod list when it is not (:mod:`modlist`), and off again in the undo;
  * warns on the live-stack hazards (text-block shadow, GLOBAL EventDB id collision, 3DModel id collision,
    highest-wins CSV shadow) without ever failing the deploy over a broken guard.

Every abort prints why to stderr and returns ``rc == 2``; nothing here calls ``sys.exit``.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from . import build as B
from . import deploybackup as _bkp
from . import hubroom
from . import modlist as _modlist
from . import pack as _pack
from . import reverttmpl as _revert
from . import stamp as _stamp
from ._fieldtext import EVENT_ID_TO_MES
from .config import ConfigError, DEFAULT_MOD_FOLDER, LANGS, ModLayout, find_game_path
from .deploy import folder_order, hub_room_alone, newgame_past_the_hub, stories_renumbered
from .eb import EbScript, disasm
from .fsutil import FileLockTimeout, atomic_write_text, locked_mod_folder, locked_sidecar

# The kit a generated revert imports when nobody names one: the directory that HOLDS this package (a checkout's
# ff9mapkit/, an installed copy's site-packages). The revert falls back to the kit beside the backups when this
# one is gone (reverttmpl), and the deploy prelude hands its own kit over on PYTHONPATH as well.
DEFAULT_KIT = Path(__file__).resolve().parent.parent

# The base characters' learn-list files (Abilities/<Name>.csv) a [[learn]] block rewrites -- the deploy ships these by
# NAME, plus a [[playable]]'s own custom preset by NUMBER (battle.characterdelta's band).
_PRESET_STEMS = {"Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant", "Cinna1", "Cinna2",
                 "Marcus1", "Marcus2", "Blank1", "Blank2", "Beatrix1", "Beatrix2", "StageZidane", "StageCinna",
                 "StageMarcus", "StageBlank"}


class DeployAbort(Exception):
    """A deploy stopped on purpose -- its reason is already printed to stderr. :func:`deploy_field_at_id` turns it
    into ``rc == 2``; it never escapes this module."""


def sandbox_name(field_id) -> str:
    """The internal field name a TEST deploy at ``field_id`` uses when no ``name`` is given: ``TESTROOM`` at 4003
    (the New-Game auto-warp and every existing 4003 revert know it by that name), else ``TEST<id>``.

    WHY a sandbox name at all: a field deployed into a test slot keeps its OWN name otherwise, and a field named
    like a live one (HUT_INT, a fork's donor) would overwrite that field's EVT/FBG files in the shared install.
    One distinct name per id is also what lets several slots coexist in one folder (4003 master + 5000 a branch).
    Pass ``name`` to deploy under the field's own identity (the Build tab's own-id and in-place routes do)."""
    fid = int(field_id)
    return "TESTROOM" if fid == 4003 else f"TEST{fid}"


def _abort(msg) -> None:
    """Print ``msg`` to stderr and stop the deploy (``rc == 2``)."""
    print(msg, file=sys.stderr)
    raise DeployAbort(msg)


def _backup(src, dst, FID):
    """Snapshot ``src`` to ``dst`` (a ``BK/<label>.preDEPLOY.<STAMP>`` name), never over an existing file."""
    try:
        _bkp.backup_exclusive(src, dst)
    except _bkp.BackupExists as _be:
        _abort(f"!! {_be}\n"
               f"!! deploy of field {FID} STOPPED part-way, before writing its revert script. Re-run it: the prelude "
               f"re-runs this slot's prior revert, and the re-run claims a fresh stamp.")


def in_place_on_donor(field_id, raw) -> bool:
    """True when ``field_id`` is a REAL-band id that the field.toml ``raw`` records as its own fork donor -- an
    in-place deploy (the fork runs in place of the real field), the one sub-4000 slot a deploy may take. The same
    recognition ``build.validate`` makes, through the same reader (``build.donor_field_id``)."""
    return int(field_id) < _pack.CUSTOM_ID_MIN and B.donor_field_id(raw) == int(field_id)


def check_slot(field_id, raw) -> int:
    """Band-check a deploy slot id and return it as an int (``ValueError`` on a bad one), BEFORE anything is built:
    the slot overrides the toml's id AFTER its author-time checks ran, so the override itself must honor the band
    law -- the custom band 4000-32767 AND the engine-reserved 9000-9012 world-dispatcher hole, where a FieldScene
    clobbers the world scripts. ``pack.check_custom_id`` owns that voice. The ONE lawful sub-4000 slot is the one
    ``build.validate`` recognises: a fork deployed IN PLACE on its own donor id (:func:`in_place_on_donor`) --
    refusing it too (the check landed 2026-08-24 without the carve-out) killed the Build tab's In-place route."""
    FID = int(field_id)
    if not in_place_on_donor(FID, raw):
        _pack.check_custom_id(FID, what="deploy slot id")
    return FID


def revert_script_path(reverts_dir, field_id) -> Path:
    """The per-id undo script a deploy at ``field_id`` writes into ``reverts_dir`` (and runs as its prelude)."""
    return Path(reverts_dir) / f"revert_deploy_{int(field_id)}.py"


def _known_as(proj, FID, name) -> tuple:
    """The name that the room is deployed under, and what it was called before when it is deployed as itself."""
    return (name, *(proj.was if (proj.field.get("id"), proj.field.get("name")) == (FID, name) else ()))


def _into_slot(proj, FID, name, text_block, game, MOD_FOLDER) -> list:
    """Give ``proj`` the id and the name it is deployed under, in memory (the field.toml is not touched), and the
    dialogue block that the caller chose. Returns what to say about it."""
    itself = (proj.field.get("id"), proj.field.get("name")) == (FID, name)
    proj.raw.setdefault("field", {}).update(id=FID, name=name)
    if text_block is not None:                             # worktree-unique mesID (avoids the shared-1073 shadow)
        proj.block = int(text_block)
    return _as_in_the_game(proj, game, MOD_FOLDER) if itself and proj.member is not None else []


#: Dialogue blocks that no room can have for its own: above the game's, below the ids of custom rooms.
_SPARE_BLOCKS = range(max(EVENT_ID_TO_MES.values()) + 1, _pack.CUSTOM_ID_MIN)


def _journeys_block(folder, room_id, names) -> "int | None":
    """The dialogue block for the room, which has or had one of ``names``, deployed alone into a mod folder that has it from
    a journey: the one it has there, for the game looks for the lines there until its next start. A journey files them
    under other numbers than some of its rooms' files say. None in every other folder: the block that the file says."""
    rows = _stamp.members(folder) if (_stamp.read(folder) or {}).get("context") == "journey" else []
    block = next((m.get("text_block") for m in rows if m.get("id") == room_id and m.get("name") in names), None)
    if block is None or not any(m.get("text_block") == block for m in rows if m.get("id") != room_id):
        return block
    # Two forks of one place share a block, and one file: with the lines of one room it would take the other's away. So the
    # room gets one of its own there. The first of them has its id for the block of all.
    own = B.default_text_block(room_id)
    return own if own != block else _SPARE_BLOCKS[room_id % len(_SPARE_BLOCKS)]


def _as_in_the_game(proj, game, MOD_FOLDER) -> list:
    """A room of a campaign, deployed as itself, keeps the story flags and the dialogue block that the game has it with.
    Where the rows of the campaign say no flags, they come from its place among them, so a room added before it moves them,
    and the other rooms in the game and the saves go by the old ones until all of it is deployed again. Returns what to say;
    raises :class:`build.BuildError` when the room would keep the player's place where another story's is."""
    try:
        game = Path(find_game_path(game))
    except ConfigError:                                    # the deploy says that itself
        return []
    if newgame_past_the_hub(game, proj.home, proj.id):
        proj.place = replace(proj.home, adopt=True)
    rows = [m for f in dict.fromkeys([MOD_FOLDER, *folder_order(game)]) for m in _stamp.members(game / f)]
    others, names = [m for m in rows if m.get("id") != proj.id], (proj.name, *proj.was)
    there = next((m for m in rows if m.get("id") == proj.id and m.get("name") in names), None)
    flags = B._FlagAlloc.for_project(proj).spans
    if proj.block is None:
        proj.block = _journeys_block(game / MOD_FOLDER, proj.id, names)
    if there is None:                                      # new in the campaign: its flags may still be another room's
        rooms = {(m.new_id, name) for m in proj.member.plan.members for name in (m.name, *m.was)}
        shared = next((m["name"] for m in others if (m.get("id"), m.get("name")) in rooms
                       and any(a <= hi and lo <= b for a, b in _stamp.blocks(m) for lo, hi in flags)), None)
        return [] if shared is None else [
            f"warning: the game's copy of the campaign does not have {proj.name} yet, and gives {shared} the story flags "
            f"that this room's scenes use: what was seen in one counts as seen in the other. Deploy the whole campaign, "
            f"and each has its own."]
    story = proj.home.story if proj.home is not None else None
    if story is not None and there.get("story") not in (None, story.number):
        raise B.BuildError(stories_renumbered(story.name, proj.member.journeys_file,
                                              "this room would keep the player's place where another story's is"))
    has = _stamp.blocks(there)
    if has == flags[:len(has)]:                            # (a block that it got since then is in no other room)
        return []
    (proj.flag_base, last), proj.more_flags = has[0], tuple(lo for lo, _hi in has[1:])
    proj.flags_per_field = last - proj.flag_base + 1

    def words(blocks) -> str:
        return ", ".join(f"{lo}-{hi}" for lo, hi in blocks)
    return [f"note: {proj.name} keeps the story flags {words(has)} (now {words(flags)}), as "
            f"in the game's copy of its campaign. The numbers in the campaign's files have moved since. To write the game's into "
            f"them: ff9mapkit write-numbers {proj.member.plan.root / 'campaign.toml'} --from game --apply"]


def _not_shown(game, MOD_FOLDER, FID, names, order=None) -> str:
    """Why this deploy changes nothing on the screen, and what does; ``""`` when it does. ``names`` = :func:`_known_as`;
    ``order`` = the mod list as the deploy will leave it, None = as it is."""
    from .deploystack import shown_instead
    same = shown_instead(game, MOD_FOLDER, FID, names, order)
    if same is None or same.relation != "shadows_us":      # a folder that is not in the list: said another way
        return ""
    over, name = same.other_folder, names[0]
    return (f"'{over}' has {name} too and stands above '{MOD_FOLDER}' in Memoria.ini, so the game uses the copy in "
            f"'{over}'. Deploy the room there as well: --id {FID} --name {name} --mod-folder {over}")


def _folder(mod_folder, toml, FID, names, game) -> tuple:
    """``(the mod folder, what the hub's room runs into there, what to say)``. A folder that somebody named is taken as it
    is. Without one it is the shared folder, unless the change would not show there: a campaign or a journey put this very
    room into a folder that the game asks first. Then it goes to that copy."""
    from .deploystack import shown_instead
    folder, name = str(mod_folder or DEFAULT_MOD_FOLDER), names[0]
    hub = hub_room_alone(toml, FID, folder, game)
    if mod_folder or name == sandbox_name(FID):
        return folder, hub, ""
    try:
        same = shown_instead(find_game_path(game), folder, FID, names)
    except ConfigError:                                    # the deploy says that itself
        return folder, hub, ""
    there = hub.other or (same.other_folder if same else "")
    if not there:
        return folder, hub, ""
    return (there, hub_room_alone(toml, FID, there, game),
            f"note: the game shows {name} from '{there}', so that is where this goes. In '{folder}' it would not show.")


def plan_field_at_id(toml, *, field_id, mod_folder, reverts_dir, name=None, text_block=None, game=None,
                     no_mod_list=False) -> dict:
    """The DRY RUN of :func:`deploy_field_at_id`: band-check the slot, lint the field, and print what a deploy
    would do. Builds nothing and touches nothing. Returns ``{"ok", "rc", "field_id", "name", "mod_folder"}``
    (``rc`` 2 on a bad slot id or a lint ERROR -- the same structural errors the build would refuse)."""
    report = {"ok": False, "rc": 2, "field_id": None, "name": None, "mod_folder": mod_folder}
    proj = B.FieldProject.load(Path(toml))
    try:
        FID = check_slot(field_id, proj.raw)
    except (TypeError, ValueError) as e:
        print(f"!! {e}", file=sys.stderr)
        return report
    slot_name = name or sandbox_name(FID)
    names = _known_as(proj, FID, slot_name)
    mod_folder, hub, moved = _folder(mod_folder, toml, FID, names, game)
    report.update(field_id=FID, name=slot_name, mod_folder=mod_folder)
    if hub.stop:
        print(f"error: {hub.stop}", file=sys.stderr)
        return report
    for line in hub.said:
        print(f"  warn  [hub] {line}")
    rep = B.lint_all(proj)
    for tag, items in rep.tagged:
        for w in items:
            print(f"  warn  [{tag}] {w}")
    if rep.errors:
        print(f"field lint FAILED ({len(rep.errors)} error(s)):", file=sys.stderr)
        for e in rep.errors:
            print("  error:", e, file=sys.stderr)
        return report
    own_name, own_id = proj.name, proj.id
    try:
        said = _into_slot(proj, FID, slot_name, text_block, game, mod_folder)
    except B.BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return report
    prior, hidden, listed = None, "", []
    try:
        where = find_game_path(game)
        prior = _revert.find_prior_revert(reverts_dir, FID, where, **_stays(FID, names, mod_folder))
        mods = _modlist.plan(where, [mod_folder], leave=no_mod_list)
        listed = _modlist.told(mods, done=False) if mods.changes or mods.problem else []
        hidden = "" if hub.other else _not_shown(where, mod_folder, FID, names, list(mods.after.names))
        where = str(where / mod_folder)
    except Exception:                                  # noqa: BLE001 -- a dry run reports it, the deploy refuses
        where = "(game install not found -- the deploy will refuse)"
    print(f"field '{own_name}' (id {own_id})  ->  field {FID} as {slot_name}, in the SHARED mod folder "
          f"'{mod_folder}'  ({where})")
    if slot_name != own_name or FID != own_id:
        print(f"  a TEST copy: the build is forced to id {FID} + name {slot_name} in memory (the field.toml is "
              f"untouched). Pass --name {own_name} --id {own_id} to deploy under its own identity.")
    for line in [*([moved] if moved else []), *said, *listed,
                 *([f"warning: this change would not show: {hidden}"] if hidden else [])]:
        print(f"  {line}")
    print(f"  text block: {proj.text_block}{'  (overridden)' if text_block is not None else ''}")
    print(f"  prior deploy of field {FID}: "
          + (f"{prior.name} found -- it is reverted FIRST, after a successful build" if prior is not None
             else "none recorded here for this folder"))
    print("  merges into the folder by id: the DictionaryPatch lines this field owns are replaced, every other "
          "field/battle/session keeps its registration; BattlePatch/TextPatch splice under this field's markers")
    print(f"  undo: {revert_script_path(reverts_dir, FID)}  (written by the deploy)")
    print("\nDRY-RUN -- no game files touched. Re-run with --apply to deploy.")
    report.update(ok=True, rc=0)
    return report


def _stays(FID, names, MOD_FOLDER) -> dict:
    """For :func:`reverttmpl.claim_prior_revert`: a room deployed under its own name may be in several mod folders, and a
    deploy into one leaves the others alone. A test slot is one place: its copy goes along to the new folder."""
    return {"mod_folder": str(MOD_FOLDER), "room": () if names[0] == sandbox_name(FID) else names}


def deploy_field_at_id(toml, *, field_id, mod_folder, backups_dir, reverts_dir, name=None, text_block=None,
                       game=None, kit=None, checkout=None, no_mod_list=False) -> dict:
    """Build ``toml`` and deploy it reversibly at ``field_id`` into the SHARED mod folder ``<game>/<mod_folder>``
    (``None`` = nobody named one: see :func:`_folder`).

    The build is forced into the slot's identity IN MEMORY (the field.toml on disk is untouched): id
    ``field_id``, name ``name`` (default :func:`sandbox_name`), and ``text_block`` when given (an in-place fork
    keeps its donor's block). ``backups_dir`` receives the pre-deploy backups; ``reverts_dir`` receives
    ``revert_deploy_<id>.py`` (+ ``revert_deploy.py``, the latest) -- and is where this id's PRIOR revert is looked
    up and run first. ``kit`` is the directory the generated revert imports ff9mapkit from (default: the one this
    package lives in); ``checkout`` names the acting checkout in the deploy ledger (``None`` on an installed copy).
    ``no_mod_list`` = keep out of the game's mod list, which the deploy otherwise puts its folder into.

    Returns a report dict: ``rc`` (0 deployed, 2 stopped -- the reason is on stderr), ``ok``, ``field_id``,
    ``name``, ``fbg``, ``text_block``, ``mod_folder``, ``revert`` (the per-id script, once written)."""
    report = {"ok": False, "rc": 2, "field_id": None, "name": None, "fbg": None, "text_block": None,
              "mod_folder": mod_folder, "revert": None}
    with contextlib.ExitStack() as stack:          # the temp build dir + the folder lock, released on ANY exit
        try:
            _deploy(stack, report, Path(toml), field_id=field_id, name=name, MOD_FOLDER=mod_folder,
                    text_block_override=text_block, game=game, BK=Path(backups_dir), OUT=Path(reverts_dir),
                    KIT=str(kit if kit is not None else DEFAULT_KIT), checkout=checkout, no_mod_list=no_mod_list)
        except DeployAbort:
            report.update(ok=False, rc=2)
        except B.BuildError as e:                  # the build refused the field: say why, as one error: line
            from .cli import error_line            # (the Workspace's Problems row), never a traceback
            print(error_line(e), file=sys.stderr)
            report.update(ok=False, rc=2)
    return report


def _deploy(stack, report, TOML, *, field_id, name, MOD_FOLDER, text_block_override, game, BK, OUT, KIT, checkout,
            no_mod_list=False):
    # Band-check the slot BEFORE anything else (check_slot): build.validate would refuse a bad id too, but this
    # fails first, with nothing built and nothing live touched. Only the load precedes it -- the one lawful
    # real-band slot (in place on the fork's own donor) is read off the field.toml.
    proj = B.FieldProject.load(TOML)
    try:
        FID = check_slot(field_id, proj.raw)
    except (TypeError, ValueError) as _e:
        _abort(f"!! {_e}")
    if in_place_on_donor(FID, proj.raw) and B.startup_rewrites_story(proj.raw) == FID:
        print(f"  !! WARNING: {B.startup_in_place_warning(FID)}")
    # The custom-field slot is a SANDBOX: force the test build to id FID + a fixed name so ANY field.toml
    # (any id/name) tests here without colliding with a live field (see sandbox_name).
    TEST_NAME = name or sandbox_name(FID)
    names = _known_as(proj, FID, TEST_NAME)
    MOD_FOLDER, hub, moved = _folder(MOD_FOLDER, TOML, FID, names, game)
    report.update(mod_folder=MOD_FOLDER)
    if hub.stop:
        raise B.BuildError(hub.stop)
    if moved:
        print(moved)
    for line in hub.said:
        print(f"warning: {line}")
    OUT.mkdir(parents=True, exist_ok=True)

    try:                                          # a room that borrows a picture can't be built without its camera
        for line in hubroom.provide(TOML, game=game, people=False):
            print(line)
    except RuntimeError as e:
        _abort(f"!! {e}")

    # build FIRST, into a private tempdir -- nothing live is touched yet. The prelude revert below used to run
    # before this, so ANY author error (a typo'd toml path at load, a lint refusal, a BuildError) aborted with
    # the slot's prior deploy ALREADY torn down: the field un-registered and its files deleted over a build
    # that never happened, and a mid-playtest ~ Reload/Warp on that id black-screened. Build failures are the
    # COMMON failure of a deploy; they must leave the live install exactly as it was.
    # The build is forced into the sandbox identity (id + name), so a field that declares id 4002 or a
    # live-colliding name still tests safely. The on-disk field.toml is untouched (override is in-memory).
    tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="deployfield_", ignore_cleanup_errors=True)))
    _orig_id, _orig_name = proj.field.get("id"), proj.field.get("name")
    for line in _into_slot(proj, FID, TEST_NAME, text_block_override, game, MOD_FOLDER):
        print(line)
    if (_orig_id, _orig_name) != (FID, TEST_NAME):
        print(f"sandbox: {_orig_name} (id {_orig_id}) -> {TEST_NAME} (id {FID}) for the test slot")
    info = B.build_mod([proj], tmp / "mod", mod_name=MOD_FOLDER)
    FBG = info["fields"][0]
    name = info["dictionary"][0].split()[4]                     # script/field name (field 4: ...area MAPID NAME textid)
    text_block = int(info["dictionary"][0].split()[5])          # textid (field 5) -> dialogue .mes block
    report.update(field_id=FID, name=name, fbg=FBG, text_block=text_block)
    tl = ModLayout(tmp / "mod")
    eb0 = tl.eb_path("us", f"EVT_{name}.eb.bytes").read_bytes()
    s0 = EbScript.from_bytes(eb0); f0 = s0.entry(0).func_by_tag(0)
    scroll = 0x71 in [i.op for i in disasm.iter_code(eb0, f0.abs_start, f0.abs_end)]
    print(f"built {FBG} | {info['dictionary'][0]} | scroll={scroll}")
    for w in info["warnings"]:                # build_mod's lint_logic + placement warnings -- the 'NPC has no
        print(f"warning: {w}")                # model -> clones the PLAYER' class the old script alone discarded

    # revert THIS id's prior deploy only (revert_deploy_<id>.py) -- NOT another id's deploy (so deploying
    # 5000 never reverts 4003) and NOT other tools' reverts (e.g. revert_alex_fast_warp.py: the Alexandria
    # fast-warp points at a slot and must SURVIVE a field deploy). Runs only after a SUCCESSFUL build (above),
    # and its exit code is CHECKED: a revert that crashed midway leaves the live folder half-reverted, and
    # deploying on top of that both hides the damage (a stale CSV/patch line the new build no longer ships
    # survives silently -> a wrong-state playtest) and OVERWRITES this script at the end -- orphaning the
    # backups the old revert pointed at.
    # What the folder registered BEFORE this deploy -- taken ahead of the prelude revert below, which strips this
    # id's own lines and restores the files it replaced. A launch-only note ("RELAUNCH to register") is owed only
    # for what this deploy actually CHANGES: judged after the prelude, a redeploy's unchanged MessageFile line read
    # as brand new and told the human to relaunch for a content edit the ~ reload picks up.
    GAME = find_game_path(game)
    live = ModLayout(GAME / MOD_FOLDER)
    _dp_pre = ({ln.strip() for ln in live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines()}
               if live.dictionary_patch.exists() else set())
    _jp_pre = live.journal_patch.read_bytes() if live.journal_patch.exists() else None
    # One NAME per field in a folder: the script and scene files are keyed by it (EVT_<name>, FBG_..._<name>), so
    # a second id under a name the folder already registers OVERWRITES that field's files and both ids load the
    # newer room. Two forks from one area got the same default name (TRNO_NATIVE) and S3's second room ate the
    # first. Refuse before anything live is touched.
    # The SAME project moved between its own id and in place on its donor is not a clash (one room either way).
    _same = {FID}
    for _v in (_orig_id, proj.field.get("source_field"), (proj.raw.get("verbatim_eb") or {}).get("donor")):
        try:
            _same.add(int(_v))
        except (TypeError, ValueError):
            pass
    for _ln in _dp_pre:
        _p = _ln.split()
        if len(_p) >= 5 and _p[0] == "FieldScene" and _p[4] == name and _p[1].lstrip("-").isdigit() \
                and int(_p[1]) not in _same:
            _abort(f"!! {MOD_FOLDER} already has a field named {name} (id {_p[1]}). Two fields with one name "
                   f"share one script and scene, so deploying this as {FID} would overwrite field {_p[1]}. "
                   f"Give this field its own name ([field] name in its .field.toml, or the Import tab's Name "
                   f"box when you fork) and deploy again.")
    # The inverse is not refused (a room renamed and redeployed at its own id is the ordinary case), but it is
    # SAID: a different room at this id is replaced, and a New Field's auto id is a hash of its name, so two
    # authors' rooms can land on one id without either typing it.
    for _ln in _dp_pre:
        _p = _ln.split()
        if len(_p) >= 5 and _p[0] == "FieldScene" and _p[1] == str(FID) and _p[4] != name:
            print(f"note: {MOD_FOLDER} had this room as {_p[4]}. Restart the game to see {name}: until then it looks for the "
                  f"room under the old name." if _p[4] in names else
                  f"note: {MOD_FOLDER} had field {_p[4]} at id {FID}; this deploy replaces it with {name}. "
                  f"If {_p[4]} is another room you still want, give one of them another id and deploy it again.")

    # [music] file: the room's own song has the room's number. Another song that somebody added under that number stays.
    from . import sound as _snd
    _song = next((e for e in _snd.songs_at(tl.root) if _snd.room_of(e) == FID), None)
    _song_pre = next((e for e in _snd.songs_at(live.root) if _song and e["id"] == _song["id"]), None)
    if _song_pre is not None and _snd.room_of(_song_pre) != FID:
        _abort(f"!! song {_song['id']} is this room's own ([music] file), but {MOD_FOLDER} has another song under that number "
               f"({_song_pre['resource_id']}). Give that one another number (`audio-import --new-song --id N`), or this room "
               f"another id.")

    # Only a revert that acts on THIS game folder: the reverts dir is shared, and running another folder's undo
    # edits an install this deploy was not pointed at. Nor one of this very room in another mod folder: it stays there.
    prior = _revert.claim_prior_revert(OUT, FID, GAME, **_stays(FID, names, MOD_FOLDER))
    listed_before = None if prior is None else _modlist.record_in(prior, MOD_FOLDER)
    if prior is not None:
        _flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0   # no console flash when called by the GUI
        # A revert pins the kit of the checkout that deployed it. Scripts written before reverttmpl learned its
        # fallback die at `import ff9mapkit` once that worktree is removed -- before touching anything -- and the
        # check below would then refuse this deploy as "possibly half-reverted". THIS kit goes on PYTHONPATH as
        # the fallback: behind the script's own sys.path pin, so a pinned kit that still exists still wins.
        _env = dict(os.environ)
        _env["PYTHONPATH"] = os.pathsep.join(p for p in (_env.get("PYTHONPATH"), KIT) if p)
        # A script with no recorded folder looks the install up when it runs, and the claim above judged it to be
        # THIS one's: an $FF9_GAME_PATH naming another install (under an explicit --game) must not redirect it.
        _env["FF9_GAME_PATH"] = str(GAME)
        _env[_modlist.AGAIN] = str(MOD_FOLDER)         # this folder stays in the game's mod list, where it is
        _pr = subprocess.run([sys.executable, str(prior)], creationflags=_flags, env=_env)
        if _pr.returncode:
            _abort(f"!! the prelude revert FAILED (exit {_pr.returncode}): {prior}\n"
                   f"!! NOT deploying on top of a possibly half-reverted folder. Fix what the traceback above "
                   f"names; if the mod folder was since wiped/replaced (a campaign deploy), delete the stale "
                   f"revert script and re-run.")

    # deploy reversibly (GAME / live were resolved above, before the prelude)
    # THE NOVEL-FIELD LAW where the engine decides it: [[prop]] motion's 0xAD/0x87 carry hotfix branches keyed on the
    # EFFECTIVE id, and ANY stacked folder's ForkDonorPatch row for this id rewrites it (a campaign's fork of 2456 or
    # 1207 left at this id -> the branch dereferences the daemon's null actor: a NullReference EVERY tick). The build
    # can only see the toml's own donor, so the live rows are checked here -- after the prelude revert (which drops
    # this id's OWN earlier fork row) and before anything live is touched.
    # [photo] is novel-only too: a donor row would make the engine's pan box and widescreen width the donor's.
    from .content import motion as _motion, photo as _photo
    if _motion.any_motion(proj.raw) or _photo.any_photo(proj.raw):
        from .deploystack import fork_donor_rows_for
        _stale = fork_donor_rows_for(GAME, FID, extra=[MOD_FOLDER])
        if _stale:
            _what = "[[prop]] motion" if _motion.any_motion(proj.raw) else "[photo]"
            _why = ("the engine would run the motion under that donor's per-field hotfixes (two dereference the "
                    "daemon's null actor)" if _what != "[photo]" else "the engine would size photo mode's pan box and "
                    "widescreen width from that donor, not this field")
            _abort(f"!! {_what}: field {FID} is novel, but a live ForkDonorPatch row still maps it to a donor: "
                   + "; ".join(f"{f}/ForkDonorPatch.txt '{r}'" for f, r in _stale)
                   + f"\n!! THE NOVEL-FIELD LAW: {_why}. Remove the row (or deploy to an id no fork used), "
                   f"then re-run. Nothing was touched.")
    # FOLDER LOCK (M8, two-level: folder THEN sidecar): hold <game>/<MOD_FOLDER>.ff9lock -- OUTSIDE the
    # folder, beside Memoria.ini -- across the WHOLE live-mutation section below (bootstrap through the
    # TextPatch splice). The per-file sidecar locks serialise RMW pairs, but a wholesale installer
    # (deploy-campaign/journey: snapshot -> rmtree -> copytree) cannot hold a sidecar INSIDE a tree it
    # deletes -- so without this lock, this deploy's LOCKED rewrites could land between that installer's
    # snapshot and rmtree and be silently destroyed (invisible to its wiped-regs guard, which compares
    # snapshot-time state). An ExitStack registered on the caller's stack, so an abort anywhere inside the
    # section still releases it. Taken AFTER the prelude revert above, which takes the same lock itself --
    # holding it across the subprocess would deadlock. A TIMEOUT aborts loudly -- proceeding unlocked is the
    # one wrong answer.
    _folder_lock = stack.enter_context(contextlib.ExitStack())
    try:
        _folder_lock.enter_context(locked_mod_folder(live.root))
    except FileLockTimeout as _lke:
        _abort(f"!! {_lke}\n"
               f"!! NOT deploying into {live.root} -- a wholesale campaign/journey install (or another "
               f"deploy/revert's live-mutation section) holds the folder lock. Nothing was touched; re-run "
               f"this deploy once the other operation finishes.")
    # bootstrap a fresh per-worktree mod folder: give it a ModDescription.xml (so Memoria's Mod Manager
    # recognizes it) and an empty DictionaryPatch.txt (so the backup/read steps below have a file).
    fresh_folder = _modlist.nothing_in(live.root)
    live.root.mkdir(parents=True, exist_ok=True)
    if not live.mod_description.exists():
        live.mod_description.write_text(
            f"<Mod>\n    <Name>{MOD_FOLDER}</Name>\n    <Author></Author>\n"
            f"    <InstallationPath>{MOD_FOLDER}</InstallationPath>\n    <Category></Category>\n"
            f"    <Description></Description>\n</Mod>\n", encoding="utf-8", newline="\n")
    if not live.dictionary_patch.exists():
        # O_EXCL: exactly one concurrent bootstrapper creates it. A plain check-then-write here could land ""
        # OVER another session's just-merged rewrite on a brand-new folder -- the same lost-line class the
        # locked merge below closes, through a different door.
        try:
            os.close(os.open(str(live.dictionary_patch), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            pass
    BK.mkdir(parents=True, exist_ok=True)                 # gitignored -- absent in a fresh clone
    # STAMP names every backup below, and the generated revert restores from exactly those names -- so it must be
    # UNIQUE per deploy. It was a one-second stamp: a scripted batch landed two deploys in one second, the later one's
    # backups OVERWROTE the earlier's (by then holding the earlier id's OWN FieldScene line + ForkDonorPatch row), and
    # the earlier id's revert deleted its .eb but RESTORED its registration -- the null-.eb black screen (six
    # story-trace rung-3 forks). claim_stamp draws a microsecond stamp and CLAIMS it by writing this first,
    # unconditional backup create-exclusive; every later backup goes through _backup, which refuses to overwrite.
    STAMP = _bkp.claim_stamp(BK, live.dictionary_patch, "DictionaryPatch.txt")   # -> BK/DictionaryPatch.txt.preDEPLOY.<STAMP>

    mes_backed = set()                                     # langs whose live .mes pre-existed (the revert restores these)
    for L in LANGS:
        lm = live.mes_path(L, text_block)
        if lm.exists():
            _backup(lm, BK / f"{L}-{text_block}.mes.preDEPLOY.{STAMP}", FID)
            mes_backed.add(L)
    # The room itself, when the folder has it: from a deploy of its whole campaign or journey, for nothing else is left
    # of this id after the prelude. Without a backup the undo took the room out of the game, and its doors led to a
    # black screen.
    for _p, _label in [*((live.eb_path(L, f"EVT_{name}.eb.bytes"), f"{L}-EVT_{name}.eb.bytes") for L in LANGS),
                       (live.mapconfig_path(f"EVT_{name}"), f"EVT_{name}.mapconfig"),
                       (live.eventanimation_path(f"EVT_{name}"), f"EVT_{name}.eventanimation")]:
        if _p.exists():
            _backup(_p, BK / _bkp.backup_name(_label, STAMP), FID)
    scene_kept = _bkp.keep_folder(live.fieldmap_dir(FBG), BK, FBG) if live.fieldmap_dir(FBG).is_dir() else None
    src_fm = tl.fieldmap_dir(FBG)
    if src_fm.exists() and any(src_fm.iterdir()):          # borrow fields ship no scene -> skip
        shutil.rmtree(live.fieldmap_dir(FBG), ignore_errors=True)
        shutil.copytree(src_fm, live.fieldmap_dir(FBG))
    mc_src = tl.mapconfig_path(f"EVT_{name}")              # native fork: the 3D-model LIGHTING config (optional)
    if mc_src.exists():
        live.mapconfig_path(f"EVT_{name}").parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mc_src, live.mapconfig_path(f"EVT_{name}"))
    ea_src = tl.eventanimation_path(f"EVT_{name}")         # the clip list a battle return re-adds (ff9mapkit.eventanim)
    if ea_src.exists():
        live.eventanimation_path(f"EVT_{name}").parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ea_src, live.eventanimation_path(f"EVT_{name}"))
    # The languages whose .mes this deploy WRITES -- the text-block guard below reads this, not the textid: a
    # field that ships no .mes (an --editable fork without --carry-text) only READS its block.
    mes_written = []
    # ...and of those, the ones written FRESH (no backup): lang -> sha256 of the bytes that landed. The revert has
    # nothing to restore for these, so it DELETES them while they still hold these bytes -- left behind, a fresh .mes
    # on a REAL block keeps overwriting that location's dialogue, and each redeploy's prelude revert used to let it
    # survive even once the field stopped shipping it (and the guard below no longer flags a leftover it did not write).
    mes_fresh = {}
    for L in LANGS:
        live.ensure_dirs(FBG, langs=[L])
        shutil.copyfile(tl.eb_path(L, f"EVT_{name}.eb.bytes"), live.eb_path(L, f"EVT_{name}.eb.bytes"))
        sm = tl.mes_path(L, text_block)
        if sm.exists():                                        # dialogue: deploy the field's .mes block
            live.mes_path(L, text_block).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sm, live.mes_path(L, text_block))
            mes_written.append(L)
            if L not in mes_backed:
                mes_fresh[L] = hashlib.sha256(live.mes_path(L, text_block).read_bytes()).hexdigest()
    # [[mint]] loose-model FBX tree (NEW additive GEO ids) -- ship the whole staged Models/ (merge into live).
    # Weapons (type 6, e.g. a [[weapon]] model mint) stage under BattleMap/BattleModel/ instead -- ship that too.
    for _sub in (("Models",), ("BattleMap", "BattleModel")):
        src_models = tl.root.joinpath("StreamingAssets", "Assets", "Resources", *_sub)
        if src_models.is_dir():
            shutil.copytree(src_models, live.root.joinpath("StreamingAssets", "Assets", "Resources", *_sub),
                            dirs_exist_ok=True)
    # [[playable]] custom_battle_anims: a minted battle model's OWN animset (loose .anim at Animations/<mintId>/<key>).
    # Ships alongside its `3DModelAnimation` DictionaryPatch lines (carried in mint_lines below). RELAUNCH to register.
    src_anims = tl.root / "StreamingAssets" / "Assets" / "Resources" / "Animations"
    if src_anims.is_dir():
        shutil.copytree(src_anims, live.root / "StreamingAssets" / "Assets" / "Resources" / "Animations",
                        dirs_exist_ok=True)

    # [[playable]] portrait: the loose Face Atlas override (a custom avatar sprite, appended non-destructively).
    src_atlas = tl.face_atlas_dir
    if src_atlas.is_dir() and any(src_atlas.iterdir()):
        live.face_atlas_dir.mkdir(parents=True, exist_ok=True)
        for _af in src_atlas.iterdir():
            if _af.is_file():
                shutil.copyfile(_af, live.face_atlas_dir / _af.name)
        print("  + Face Atlas override (custom menu portrait) -> RELAUNCH to apply (read at launch, not the menu reload)")

    # [music] file = the room's own track: ship its OGG, which is named after the room, and add its row to the folder's list
    # of songs. Every other row stays, so successive deploys accumulate their songs. A minted id needs no PriorityToOGG (no
    # bundled .akb to lose to). The undo leaves the song in place: no field plays it any more.
    if _song:
        _rel = _snd.override_rel_path(_song["resource_id"])
        (live.root / _rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tl.root / _rel, live.root / _rel)
        _live_manifest = _snd.manifest_override_path(live.root)
        _live_manifest.parent.mkdir(parents=True, exist_ok=True)   # the lock sidecar needs the dir too
        # LOCKED read->merge->write on <MusicMetaData.txt>.lock -- same lost-update class as the patch files:
        # deploys ACCUMULATE their songs by merging into the live manifest, so two concurrent music
        # deploys into one folder can drop each other's new ids in the read-to-write window.
        try:
            with locked_sidecar(_live_manifest):
                _built = _snd.parse_manifest(_snd.manifest_override_path(tl.root).read_text(encoding="utf-8"))
                _there = (_snd.parse_manifest(_live_manifest.read_text(encoding="utf-8"))
                          if _live_manifest.exists() else [])
                atomic_write_text(_live_manifest, _snd.serialize_manifest(_snd.join_lists([_there, _built])[0]),
                                  newline="\n")
        except FileLockTimeout as _lke:
            _abort(f"!! {_lke}\n"
                   f"!! NOT merging the music manifest {_live_manifest} -- the theme's song id would stay "
                   f"unregistered. Re-run this deploy once the other writer finishes.")
        print(f"  = [music] song {_song['id']} (RELAUNCH to hear a changed track)" if _song_pre else
              f"  + [music] song {_song['id']} -> RELAUNCH to register it + set MusicVolume > 0")
    mint_lines = info.get("mint_lines", [])
    # `3DModel <id> <NAME>` register a GEO id; `3DModelAnimation <key> <ANH_NAME>` register a custom anim (custom_battle_
    # anims). Drop stale registrations by the EXACT GEO id / anim key THIS deploy owns (carried in mint_lines) -- NEVER
    # by the GEO middle-block an ANH name shares. A block-wide drop also wiped a FOREIGN `3DModelAnimation` line that
    # merely shares a minted model's block -- e.g. a clip `ff9mapkit model-anim-new` wrote straight into DictionaryPatch
    # BETWEEN deploys (the vanished key 60001 on field 30057). Exact id/key matching leaves those foreign lines intact.
    from . import dictpatch as _dp
    mint_ids = _dp.mint_model_ids(mint_lines)
    mint_anim_keys = _dp.mint_anim_keys(mint_lines)
    charname_lines = info.get("charname_lines", [])   # [[playable]] CharacterDefaultName <id> <SYM> <name> (per-lang)
    charname_keys = {(p[1], p[2]) for p in (ln.split() for ln in charname_lines) if len(p) >= 3}   # (char-id, lang)
    status_icon_lines = info.get("status_icon_lines", [])   # [[playable]] custom-status Buff/DebuffIcon <statusId> <sprite>
    status_icon_ids = {p[1] for p in (ln.split() for ln in status_icon_lines) if len(p) >= 2}       # status ids being re-set
    # A live DictionaryPatch line THIS deploy owns -- filtered out below and re-appended fresh, and handed to the
    # foreign-drop guard as its `owned=` predicate. ONE rule, from the library, deliberately: the hand-rolled copy
    # that used to sit here matched on column 2 alone, so deploying a field in the 6000s claimed another session's
    # `3DModel <same number>` (mint GEO ids start at 6000, the custom field band is 4000-9899 -- they OVERLAP),
    # stripped it from the rewrite AND silenced the warning about it. See dictpatch.owned_predicate.
    # `MessageFile <block>` for a CUSTOM (non-real) mesID. WITHOUT this the field's FieldScene line lands but
    # DataPatchers' `!FF9DBAll.MesDB.ContainsKey(mesID)` gate fails and it SKIPS the whole scene -> the field is
    # never registered -> BLACK SCREEN with no in-game error (only "invalid message file ID N" in Memoria.log).
    # Owned by BLOCK, not by FID: they coincide for a derived block but not for an explicit one (field 4005 sits
    # on block 30110), so a redeploy replaces its own line and a foreign folder's survives.
    message_file_lines = info.get("message_file_lines", [])
    message_blocks = {p[1] for p in (ln.split() for ln in message_file_lines) if len(p) >= 2}
    _dp_owned = _dp.owned_predicate(fid=FID, model_ids=mint_ids, anim_keys=mint_anim_keys,
                                    status_icon_ids=status_icon_ids, charname_keys=charname_keys,
                                    text_blocks=message_blocks)
    # LOCKED read->merge->write: hold <DictionaryPatch>.lock (fsutil.locked_sidecar) across the whole window.
    # ATOMIC (below) makes the rewrite all-or-nothing but does NOT serialise two rewriters -- 18+ sessions
    # share this install, and a concurrent deploy/revert into the SAME folder that reads while we are between
    # read and write re-writes the file WITHOUT our line (or we without theirs): a lost FieldScene line is the
    # null-.eb black screen, and the foreign-drop guard cannot see it because the drop happens in the OTHER
    # process's window. A lock TIMEOUT aborts LOUDLY below -- proceeding unlocked is the one wrong answer.
    try:
        with locked_sidecar(live.dictionary_patch):
            _dp_before = (live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines()
                          if live.dictionary_patch.exists() else [])
            dp = [ln for ln in _dp_before if ln.strip() and not _dp_owned(ln)]
            dp += message_file_lines               # `MessageFile <block>` -- MUST precede the FieldScene line
            dp += mint_lines                       # `3DModel <id> <name>` -- register minted ids (read at launch)
            dp += charname_lines                   # `CharacterDefaultName <id> <SYM> <name>` -- 13th+ char name (launch)
            dp += status_icon_lines                # `BuffIcon/DebuffIcon <statusId> <sprite>` -- custom-status HUD icon (launch)
            dp.append(info["dictionary"][0])
            dp += info.get("location_lines", [])   # [field] location -> LocationName <id> <title> (id-keyed, removed above with the FieldScene line)
            # ATOMIC: a half-written DictionaryPatch (Ctrl-C, disk-full) unregisters EVERY field in the folder at
            # the next launch -- the null-.eb black screen, folder-wide -- and this file carries OTHER sessions' lines.
            atomic_write_text(live.dictionary_patch, "\n".join(dp) + "\n", newline="\n")
    except FileLockTimeout as _lke:
        _abort(f"!! {_lke}\n"
               f"!! NOT rewriting {live.dictionary_patch}. This slot's prior registration was already removed "
               f"by the prelude revert, so field {FID} stays UNREGISTERED (a warp to it black-screens) until a "
               f"re-run completes -- re-run this deploy once the other writer finishes.")
    _dropped = _dp.foreign_registrations_dropped(_dp_before, dp, owned=_dp_owned)   # a line this deploy does NOT own
    if _dropped:
        print("  !! WARNING: this deploy dropped DictionaryPatch registration(s) it does not own. A foreign "
              "`FieldScene <id>` means that field id is NO LONGER REGISTERED -- the engine loads a null .eb and "
              "the field BLACK-SCREENS in game with no error. A foreign 3DModel/3DModelAnimation (e.g. a "
              "`model-anim-new` clip) is a lost model/clip. RE-ADD them now, or re-deploy the owning field:")
        for _dl in _dropped:
            print(f"       {_dl}")
    _n_model = sum(1 for ml in mint_lines if ml.startswith("3DModel "))
    _n_anim = sum(1 for ml in mint_lines if ml.startswith("3DModelAnimation "))
    if _n_model:
        print(f"  + {_n_model} mint 3DModel line(s) + staged Models/ -> RELAUNCH to register the new id(s)")
    if _n_anim:
        print(f"  + {_n_anim} 3DModelAnimation line(s) + staged Animations/ (custom_battle_anims) -> RELAUNCH to register")
    if charname_lines:
        print(f"  + {len(charname_lines)} CharacterDefaultName line(s) ([[playable]]) -> RELAUNCH to apply the name")
    if status_icon_lines:
        print(f"  + {len(status_icon_lines)} custom-status icon line(s) (Buff/DebuffIcon) -> RELAUNCH to apply")
    if message_file_lines:
        # a redeploy re-adding its own lines: the block is registered, and the room was on it before
        if all(ln.strip() in _dp_pre for ln in (*message_file_lines, info["dictionary"][0])):
            print(f"  = {message_file_lines[0]}  (unchanged since the last deploy: text edits reach the game on "
                  f"~ Reload field)")
        else:
            print(f"  + {message_file_lines[0]}  -> RELAUNCH to register the custom text block "
                  f"(DictionaryPatch is read once at launch, not on a menu reload)")
    if info.get("location_lines"):                  # the directive is read from DictionaryPatch at LAUNCH, not on a menu reload
        if all(ll.strip() in _dp_pre for ll in info["location_lines"]):
            print(f"  = {info['location_lines'][0]}  (unchanged since the last deploy)")
        else:
            print(f"  + {info['location_lines'][0]}  -> RELAUNCH to apply (DictionaryPatch is read at launch, "
                  f"not the menu reload)")

    # ForkDonorPatch.txt: ANY fork (verbatim OR native/synth) needs its `<forkId> <donorRealId>` mapping so the
    # engine's fork-donor remap suite (s24-s33: off-mesh exemptions, the NAME-keyed overlay-occlusion offsets, scroll
    # binds, ...) still fires for the custom id. deploy_field historically emitted it ONLY for verbatim forks, so a
    # NATIVE/SYNTH fork lost ALL fork-donor behaviors -- most visibly, character-vs-overlay OCCLUSION broke for the
    # whole donor field (s31 FieldMapExtraOffset can't resolve the fork name -> donor; the recurring hand-written
    # `4003 1860`). The donor is recorded by the import (`[verbatim_eb] donor` OR `[field] source_field`) and
    # read by _verbatim_donor_id, so emit for both. Merged non-clobbering, reversible. Read at LAUNCH -> RELAUNCH.
    from . import forkdonor as _fdon
    fork_revert_code = ""
    _donor = B._verbatim_donor_id(proj)
    _fdp = live.root / "ForkDonorPatch.txt"
    if _donor and _donor != FID:
        # LOCKED read->merge->write: hold <ForkDonorPatch>.lock across the window (own sidecar per target file
        # -- the same fsutil.locked_sidecar the DictionaryPatch rewrite above holds on ITS file). merge_row is
        # a non-clobbering splice, but non-clobbering only against what it READ: a concurrent pair into the
        # same folder still drops each other's rows in the read-to-write window. The backup sits inside the
        # lock too, so it snapshots the exact state the merge read.
        try:
            with locked_sidecar(_fdp):
                if _fdp.exists():
                    _backup(_fdp, BK / f"ForkDonorPatch.txt.preDEPLOY.{STAMP}", FID)
                atomic_write_text(_fdp, _fdon.merge_row(_fdp.read_text(encoding="utf-8-sig") if _fdp.exists() else "",
                                                        FID, _donor), newline="\n")
        except FileLockTimeout as _lke:
            _abort(f"!! {_lke}\n"
                   f"!! NOT merging the fork-donor row into {_fdp}. Field {FID} is registered but its s24-s33 "
                   f"donor behaviors (occlusion, off-mesh exemptions) would stay OFF -- re-run this deploy once "
                   f"the other writer finishes.")
        # SURGICAL revert (forkdonor.revert_row): drop OUR row from the file as it stands AT REVERT TIME and
        # re-add the row we had pre-deploy -- never a snapshot restore/unlink, which deleted every row a LATER
        # fork's deploy added (that fork then silently lost its s24-s33 donor remap: occlusion, off-mesh).
        # LOCKED like the deploy-side splice; a timeout PROPAGATES (the deploy prelude checks the exit code).
        fork_revert_code = (
            '\nfrom ff9mapkit import forkdonor as _fdm'
            '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
            '\n_fdb = BK/f"ForkDonorPatch.txt.preDEPLOY.{STAMP}"'
            '\n_fdl = live.root/"ForkDonorPatch.txt"'
            '\nwith _lsc(_fdl):'
            '\n    _fdn = _fdm.revert_row(_fdl.read_text(encoding="utf-8-sig") if _fdl.exists() else "",'
            f'\n                          _fdb.read_text(encoding="utf-8-sig") if _fdb.exists() else "", {FID})'
            '\n    if _fdn: _awt(_fdl, _fdn, newline="\\n")'
            '\n    elif _fdl.exists(): _fdl.unlink()')
        print(f"  + ForkDonorPatch.txt ({FID} -> donor {_donor}; RELAUNCH to apply -- read at launch, not the menu reload)")
    # Item-data CSV deltas: mod-GLOBAL files build_mod emits when the field carries [start_inventory]/[[equipment]]
    # (the new-game starting bag/gear, read at NEW-GAME init) or [[shop]] (custom shop inventories, merged by id).
    # Deployed only when present, each reversibly (backup pre-existing / delete a newly-created one on revert).
    # The folder's table may have other rooms' rows too, so the two are joined by id, as the game joins two folders' tables.
    from .content.itemdata import join_tables
    csv_reverts = []
    for src_csv, live_csv, label in ((tl.initial_items_csv, live.initial_items_csv, "InitialItems"),
                                     (tl.default_equipment_csv, live.default_equipment_csv, "DefaultEquipment"),
                                     (tl.shop_items_csv, live.shop_items_csv, "ShopItems"),
                                     (tl.synthesis_csv, live.synthesis_csv, "Synthesis"),
                                     (tl.weapons_csv, live.weapons_csv, "Weapons"),
                                     (tl.armors_csv, live.armors_csv, "Armors"),
                                     (tl.items_csv, live.items_csv, "Items"),
                                     (tl.stats_csv, live.stats_csv, "Stats"),
                                     (tl.item_effects_csv, live.item_effects_csv, "ItemEffects"),
                                     (tl.item_equip_patch_txt, live.item_equip_patch_txt, "ItemEquipPatch"),
                                     (tl.bench_flags_txt, live.bench_flags_txt, "BenchFlags"),
                                     (tl.localization_patch_txt, live.localization_patch_txt, "LocalizationPatch"),
                                     (tl.actions_csv, live.actions_csv, "Actions"),
                                     (tl.status_data_csv, live.status_data_csv, "StatusData"),
                                     (tl.status_sets_csv, live.status_sets_csv, "StatusSets"),
                                     (tl.magic_sword_sets_csv, live.magic_sword_sets_csv, "MagicSwordSets"),
                                     (tl.base_stats_csv, live.base_stats_csv, "BaseStats"),
                                     (tl.character_parameters_csv, live.character_parameters_csv, "CharacterParameters"),
                                     (tl.battle_parameters_csv, live.battle_parameters_csv, "BattleParameters"),
                                     (tl.command_sets_csv, live.command_sets_csv, "CommandSets"),
                                     (tl.commands_csv, live.commands_csv, "Commands"),
                                     (tl.leveling_csv, live.leveling_csv, "Leveling"),
                                     (tl.ability_gems_csv, live.ability_gems_csv, "AbilityGems"),
                                     (tl.ability_features_txt, live.ability_features_txt, "AbilityFeatures")):
        if not src_csv.exists():
            continue
        ext = src_csv.suffix                                  # .csv for the deltas; .txt for AbilityFeatures
        live_csv.parent.mkdir(parents=True, exist_ok=True)
        had = live_csv.exists()
        both = None
        if had:
            _backup(live_csv, BK / f"{label}{ext}.preDEPLOY.{STAMP}", FID)
            if ext == ".csv":                                 # another room's shop stays open
                both = join_tables(live_csv.read_bytes(), src_csv.read_bytes(), src_csv.name)
        live_csv.write_bytes(both[0] if both else src_csv.read_bytes())
        csv_reverts.append((label, str(live_csv), had))
        print(f"  + {label}{ext} (data delta{', beside the rows that the folder has' if both else ''})")
    # [[learn]] -> per-preset Abilities/<Name>.csv (a FILE SET, one whole file per touched preset). Walk the staging
    # Abilities dir; each preset file gets its own reversible backup/restore (joins csv_reverts).
    from .battle import characterdelta as _cdband   # the custom preset band (one learn file per character)
    _abil_dir = tl.abilities_csv("Zidane").parent
    if _abil_dir.is_dir():
        for _f in sorted(_abil_dir.glob("*.csv")):
            # base preset learn files by NAME, plus a 13th-char's OWN custom preset by NUMERIC name (Abilities/20.csv,
            # the kit's custom preset band; [playable.abilities]). Skip AbilityGems.csv (handled in the main loop above).
            # WITHOUT the custom-band case the learn file never deploys -> the engine's FF9Abil_HasAp is false -> the
            # char knows EVERY pool spell (no AP gating), which is exactly the "knows all black+white magic" bug. The
            # band comes from the kit, never a literal here: a copied 20-23 silently dropped every preset past 23.
            if _f.stem not in _PRESET_STEMS and not (_f.stem.isdigit()
                                                     and _cdband._PRESET_CUSTOM_MIN <= int(_f.stem) <= _cdband._PRESET_CUSTOM_MAX):
                continue
            _live_f = live.abilities_csv(_f.stem)
            _live_f.parent.mkdir(parents=True, exist_ok=True)
            _had = _live_f.exists()
            if _had:
                _backup(_live_f, BK / f"{_f.stem}.csv.preDEPLOY.{STAMP}", FID)
            shutil.copyfile(_f, _live_f)
            csv_reverts.append((_f.stem, str(_live_f), _had))
            print(f"  + Abilities/{_f.stem}.csv (learn list)")
    # [[playable]] rename screen: one background per custom character (FF9_Data/EmbeddedAsset/UI/Sprites/name<id>, an
    # extensionless PNG that NameSettingUI loads by that bare path). Each file gets its own reversible backup (joins
    # csv_reverts). Read when the screen opens, so a re-deploy shows at the next rename.
    _rn_dir = tl.rename_screen_dir
    if _rn_dir.is_dir():
        for _f in sorted(_rn_dir.iterdir()):
            if not (_f.is_file() and _f.name.startswith("name") and _f.name[4:].isdigit()):
                continue
            _live_f = live.rename_screen_dir / _f.name
            _live_f.parent.mkdir(parents=True, exist_ok=True)
            _had = _live_f.exists()
            if _had:
                _backup(_live_f, BK / f"{_f.name}.preDEPLOY.{STAMP}", FID)
            shutil.copyfile(_f, _live_f)
            csv_reverts.append((_f.name, str(_live_f), _had))
            print(f"  + {_f.name} (rename-screen background)")
    # [playable.abilities] minted unique command -> a per-lang com_name.mes NAME overlay (FF9_Data/embeddedasset/text/
    # <lang>/command/). Each lang's file gets its own reversible backup/restore (joins csv_reverts). WITHOUT this the
    # Commands.csv pool + CommandSets slot deploy (the command works) but shows a blank/placeholder name, not the mint.
    for _lang in LANGS:
        _src_cn = tl.command_name_mes(_lang)
        if not _src_cn.exists():
            continue
        _live_cn = live.command_name_mes(_lang)
        _live_cn.parent.mkdir(parents=True, exist_ok=True)
        _had = _live_cn.exists()
        if _had:
            _backup(_live_cn, BK / f"com_name-{_lang}.mes.preDEPLOY.{STAMP}", FID)
        shutil.copyfile(_src_cn, _live_cn)
        csv_reverts.append((f"com_name-{_lang}", str(_live_cn), _had))
        print(f"  + text/{_lang}/command/com_name.mes (command name)")
    # [playable.abilities] inline custom ability -> a per-lang aa_name.mes NAME overlay (the Actions.csv row itself rides
    # the "Actions" CSV sync above). Same reversible backup/restore pattern as com_name.
    for _lang in LANGS:
        _src_an = tl.ability_name_mes(_lang)
        if not _src_an.exists():
            continue
        _live_an = live.ability_name_mes(_lang)
        _live_an.parent.mkdir(parents=True, exist_ok=True)
        _had = _live_an.exists()
        if _had:
            _backup(_live_an, BK / f"aa_name-{_lang}.mes.preDEPLOY.{STAMP}", FID)
        shutil.copyfile(_src_an, _live_an)
        csv_reverts.append((f"aa_name-{_lang}", str(_live_an), _had))
        print(f"  + text/{_lang}/ability/aa_name.mes (ability name)")
    # [[folklore]] codex entries -> the three per-lang KeyItem text overlays (FF9_Data/embeddedasset/text/<lang>/
    # keyitem/). Same reversible backup/restore pattern as com_name/aa_name. KeyItem text is imported ONCE at engine
    # startup (KeyItemImporter.LoadInternal) -- there is NO hot-reload for it, so the first deploy AND every text
    # edit need a RELAUNCH (the ~ reload re-reads only the field's .eb/.mes/scene/walkmesh).
    _folk_deployed = False
    for _lang in LANGS:
        for _chan, _path_fn in (("imp_name", "keyitem_name_mes"), ("imp_help", "keyitem_help_mes"),
                                ("imp_skin", "keyitem_skin_mes")):
            _src_fk = getattr(tl, _path_fn)(_lang)
            if not _src_fk.exists():
                continue
            _live_fk = getattr(live, _path_fn)(_lang)
            _live_fk.parent.mkdir(parents=True, exist_ok=True)
            _had = _live_fk.exists()
            if _had:
                _backup(_live_fk, BK / f"{_chan}-{_lang}.mes.preDEPLOY.{STAMP}", FID)
            shutil.copyfile(_src_fk, _live_fk)
            csv_reverts.append((f"{_chan}-{_lang}", str(_live_fk), _had))
            _folk_deployed = True
    # the codex registry sidecar (categories + the s45 screen's entry set + the Key-Items filter)
    _src_fp = tl.folklore_patch
    if _src_fp.exists():
        _live_fp = live.folklore_patch
        _had = _live_fp.exists()
        if _had:
            _backup(_live_fp, BK / f"FolklorePatch.txt.preDEPLOY.{STAMP}", FID)
        shutil.copyfile(_src_fp, _live_fp)
        csv_reverts.append(("FolklorePatch", str(_live_fp), _had))
        _folk_deployed = True
        print("  + FolklorePatch.txt (Folklore codex registry)")
    # the completion-Journal catalog sidecar (sections + entries + deferred; the s81+ menu's data --
    # read once per process by JournalRegistry, so a catalog edit needs a RELAUNCH, not ~ reload)
    _src_jp = tl.journal_patch
    if _src_jp.exists():
        _live_jp = live.journal_patch
        _had = _live_jp.exists()
        if _had:
            _backup(_live_jp, BK / f"JournalPatch.txt.preDEPLOY.{STAMP}", FID)
        shutil.copyfile(_src_jp, _live_jp)
        csv_reverts.append(("JournalPatch", str(_live_jp), _had))
        if _jp_pre is not None and _jp_pre == _src_jp.read_bytes():    # byte-identical to what was live
            print("  = JournalPatch.txt (completion-Journal catalog, unchanged since the last deploy)")
        else:
            print("  + JournalPatch.txt (completion-Journal catalog) -> RELAUNCH to apply (loads once per process)")
    if _folk_deployed:
        print("  + text/<lang>/keyitem/{imp_name,imp_help,imp_skin}.mes (Folklore codex) -> RELAUNCH to apply "
              "(KeyItem text + the FolklorePatch registry load once per process, not the ~ reload)")
        # The one config hazard: [Import] Enabled=1 makes TextImporter run the EXTERNAL combined-KeyItems.strings
        # path and skip the cumulative .mes import entirely -> the codex text would silently never load.
        _ini = Path(GAME) / "Memoria.ini"
        if _ini.exists():
            _in_import = False
            for _ln in _ini.read_text(encoding="utf-8", errors="replace").splitlines():
                _s = _ln.strip()
                if _s.startswith("["):
                    _in_import = _s.lower() == "[import]"
                elif _in_import and _s.lower().replace(" ", "").startswith("enabled=1"):
                    print("  !! Memoria.ini [Import] Enabled=1 -- Folklore text will NOT load (the external "
                          "text-import path skips the cumulative KeyItem .mes). Set [Import] Enabled=0.")
                    break
    # [playable.abilities] SCRIPTED custom ability (`script = {template/body}`) -> the minted battle-FORMULA DLL
    # (Memoria.Scripts.<MOD>.dll) the engine Assembly.LoadFile's IN ADDITION to its base (project-ff9-scripts-dll).
    # The DLL is the load-bearing artifact -> ship it reversibly (backup/restore/delete, like the CSVs; it joins
    # csv_reverts). Its C# Sources are runtime-INERT -> copied additively for provenance + a future recompile. The
    # Actions.csv scriptId repoint rides the "Actions" sync above. LOADED ONCE AT THE TITLE SCREEN -> RELAUNCH (not ~).
    _src_dll = tl.scripts_dll(MOD_FOLDER)
    if _src_dll.exists():
        from .battle import scriptcompile as _scomp
        _live_dll = live.scripts_dll(MOD_FOLDER)
        _live_dll.parent.mkdir(parents=True, exist_ok=True)
        _had_dll = _live_dll.exists()
        if _had_dll:
            _backup(_live_dll, BK / f"{_src_dll.name}.preDEPLOY.{STAMP}", FID)
        try:
            shutil.copyfile(_src_dll, _live_dll)
        except OSError as _dllerr:
            # A running FF9 process memory-maps its loaded Scripts DLL (Assembly.LoadFile) -> Windows refuses to
            # open it for writing (surfaces as a confusing errno, not a plain PermissionError). The backup above
            # already succeeded and nothing live was touched -- just a blocked write, not a corrupted deploy.
            _abort(f"\n!! could not write {_live_dll.name}: {_dllerr}\n"
                   f"   FF9 is very likely still RUNNING with this DLL loaded (it stays mapped even at the title "
                   f"screen). Fully QUIT the game (not just return to title), then re-run this deploy.")
        csv_reverts.append((_src_dll.stem, str(_live_dll), _had_dll))    # stem+".dll" -> the revert codegen's {label}{ext}
        # carry the build stamp (which engine the DLL was compiled against) so the health check / a redeploy can WARN
        # on version drift before the game throws a MissingMemberException at cast (project-ff9-scripts-dll).
        _src_stamp, _live_stamp = _scomp._stamp_path(_src_dll), _scomp._stamp_path(_live_dll)
        if _src_stamp.exists():
            _had_stamp = _live_stamp.exists()
            if _had_stamp:
                _backup(_live_stamp, BK / f"{_live_stamp.name}.preDEPLOY.{STAMP}", FID)
            shutil.copyfile(_src_stamp, _live_stamp)
            csv_reverts.append((_live_stamp.stem, str(_live_stamp), _had_stamp))    # stem+".json" -> revert {label}{ext}
        # Sources are runtime-INERT (the game loads only the DLL) -- shipped for provenance + live recompiles.
        # BUILD-owned dirs (Battle formulas, [difficulty], the Overload hub) are REPLACED wholesale: a stale live
        # copy of a removed feature would silently resurrect it at the next live recompile. LIVE-owned feature
        # dirs (battle telemetry) are never touched by the copy.
        from .battle import overload as _ovl
        _src_srcroot = tl.scripts_dir / "Sources"
        _build_dirs = set(_ovl.build_owned_dirs())
        if _src_srcroot.is_dir():                             # anything the BUILD emitted is build-owned by definition
            _build_dirs |= {d.name for d in _src_srcroot.iterdir() if d.is_dir()}
        for _dname in sorted(_build_dirs):
            _src_d, _live_d = _src_srcroot / _dname, live.scripts_dir / "Sources" / _dname
            shutil.rmtree(_live_d, ignore_errors=True)
            if _src_d.is_dir():
                shutil.copytree(_src_d, _live_d)
        print(f"  + {_src_dll.name} (mod scripts DLL) -> RELAUNCH to load (once at title, not the menu reload)")
        # HOOK STICKINESS (generic -- one path for telemetry + whatever Overload feature comes next): the build's
        # DLL was compiled from the BUILD's sources alone, so a LIVE-owned Overload feature (battle telemetry)
        # would be silently dropped by the copy above -> regenerate the hub + recompile the live DLL from ALL
        # live sources to fold it back in (ff9mapkit.battle.overload.compile_live).
        if _ovl.has_live_extras(live):
            _names = ", ".join(f["name"] for f in _ovl.live_extras(live))
            try:
                _ovl.compile_live(live.root, game=GAME)
                print(f"  + recompiled {_live_dll.name} WITH the live Overload feature(s): {_names} (they stay on)")
            except _scomp.ScriptCompileError as _te:
                print(f"  !! could not fold the live Overload feature(s) ({_names}) back into {_live_dll.name}: {_te}")
        _drift = _scomp.engine_drift_warning(_live_dll, game=GAME)       # normally quiet (just built vs this install)
        if _drift:
            print(f"  !! {_drift}")
    csv_revert_code = ""
    for _label, _live, _had in csv_reverts:
        _ext = Path(_live).suffix                             # backup keeps the real extension (.csv / .txt)
        if _had:
            csv_revert_code += f'\nshutil.copyfile(BK/f"{_label}{_ext}.preDEPLOY.{{STAMP}}", Path({_live!r}))'
        else:
            csv_revert_code += f'\n_p = Path({_live!r})\nif _p.exists(): _p.unlink()'
    # These CSVs are read ONCE at engine startup (static ctors: ff9weap/ff9armor/ff9item) or at New-Game init -- the
    # menu Reload re-reads only the field's .eb/.mes/scene/walkmesh, NOT item/stat data -> a change needs a RELAUNCH.
    _STARTUP_CSVS = {"Weapons", "Armors", "Items", "Stats", "ItemEffects", "ItemEquipPatch", "BenchFlags", "LocalizationPatch", "InitialItems", "ShopItems", "Synthesis",
                     "DefaultEquipment", "Actions", "StatusData", "StatusSets", "BaseStats", "Leveling", "AbilityGems",
                     "AbilityFeatures", "MagicSwordSets", "CharacterParameters", "BattleParameters", "CommandSets",
                     "Commands"}
    if any(_l in _STARTUP_CSVS for _l, _, _ in csv_reverts):
        print("  !! item/stat CSVs load at game startup (or New-Game init) -> RELAUNCH to apply (~ Reload won't)")

    # BattlePatch.txt: the field's Phase-4 enemy/attack/scene tuning ([[battle_patch]] / [[battle_enemy]] /
    # [[battle_attack]]) + any per-encounter BGM. build_mod emits the COMPLETE block into the built mod; we SPLICE
    # it into the live file under this field's `//` sentinel markers -- NON-clobbering (a co-deployed battle's
    # BGM/repoint lines + a stacked worktree's lines survive) and reversible. The engine skips `//` lines, and
    # BattlePatch is parsed once at startup -> a battle-tuning change needs a RELAUNCH (not just ~ Reload).
    from .battle import battlepatch as _bp
    _built_block = ([ln for ln in tl.battle_patch.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
                    if tl.battle_patch.exists() else [])
    bp_revert_code = ""
    # LOCKED read->merge->write: hold <BattlePatch>.lock across the whole window (own sidecar per target
    # file, same fsutil.locked_sidecar as the DictionaryPatch rewrite above). merge_battle_patch is a
    # non-clobbering splice, but only against what it READ -- a concurrent pair into the same folder still
    # drops each other's blocks in the read-to-write window. The has_block trigger reads the live text, so
    # the lock spans it too (deciding on a stale read reopens the same window).
    # Trigger on the EXACT begin marker, never a substring: "ff9mapkit field 300" is a prefix of field 3000's
    # marker, and a false trigger armed a revert for a field that owned no block at all.
    try:
        with locked_sidecar(live.battle_patch):
            _live_bp_text = live.battle_patch.read_text(encoding="utf-8-sig") if live.battle_patch.exists() else ""
            if _built_block or _bp.has_block(_live_bp_text, FID):
                if live.battle_patch.exists():
                    _backup(live.battle_patch, BK / f"BattlePatch.txt.preDEPLOY.{STAMP}", FID)
                _merged = _bp.merge_battle_patch(_live_bp_text, _built_block, FID)
                if _merged:
                    atomic_write_text(live.battle_patch, _merged, newline="\n")
                elif live.battle_patch.exists():
                    live.battle_patch.unlink()
                # SURGICAL revert (battlepatch.revert_splice): restore OUR pre-deploy block into the file as it
                # stands AT REVERT TIME -- never a snapshot restore, which re-clobbered every block a co-deploy
                # spliced in between (a battle's tuning silently vanished on this field's next redeploy prelude).
                # LOCKED like the deploy-side splice; a timeout PROPAGATES (the prelude checks the exit code).
                bp_revert_code = (
                    '\nfrom ff9mapkit.battle import battlepatch as _bpm'
                    '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
                    '\n_bpb = BK/f"BattlePatch.txt.preDEPLOY.{STAMP}"'
                    '\nwith _lsc(live.battle_patch):'
                    '\n    _bpn = _bpm.revert_splice(live.battle_patch.read_text(encoding="utf-8-sig") if live.battle_patch.exists() else "",'
                    f'\n                             _bpb.read_text(encoding="utf-8") if _bpb.exists() else "", {FID})'
                    '\n    if _bpn: _awt(live.battle_patch, _bpn, newline="\\n")'
                    '\n    elif live.battle_patch.exists(): live.battle_patch.unlink()')
    except FileLockTimeout as _lke:
        _abort(f"!! {_lke}\n"
               f"!! NOT splicing the [[battle_patch]] block into {live.battle_patch} -- the field is deployed "
               f"but its battle tuning is NOT. Re-run this deploy once the other writer finishes.")
    if bp_revert_code and _built_block:
        print(f"  + BattlePatch.txt (battle tuning + BGM, merged under field-{FID} markers; RELAUNCH to apply)")

    # TextPatch.txt: the field's item NAME/DESCRIPTION overrides ([[item_text]] -> >DATABASE find/replace).
    # Same non-clobbering splice-under-`//`-markers as BattlePatch (another field's item text + a stacked
    # worktree's lines survive) and reversible. The engine skips `//` lines; TextPatch is read once at
    # DataPatchers.Initialize (AssetManager bring-up) -> a text change needs a RELAUNCH (not just ~ Reload).
    from .content import itemtext as _itxt
    _built_tp = ([ln for ln in tl.text_patch.read_text(encoding="utf-8").splitlines() if ln.strip()]
                 if tl.text_patch.exists() else [])
    tp_revert_code = ""
    # LOCKED read->merge->write on <TextPatch>.lock -- same lost-update class + same shape as the BattlePatch
    # splice above (the has_block trigger read sits inside the lock too).
    try:
        with locked_sidecar(live.text_patch):
            _live_tp_text = live.text_patch.read_text(encoding="utf-8") if live.text_patch.exists() else ""
            if _built_tp or _itxt.has_block(_live_tp_text, FID):   # exact marker, same as the BattlePatch trigger
                if live.text_patch.exists():
                    _backup(live.text_patch, BK / f"TextPatch.txt.preDEPLOY.{STAMP}", FID)
                _merged_tp = _itxt.merge_text_patch(_live_tp_text, _built_tp, FID)
                if _merged_tp:
                    atomic_write_text(live.text_patch, _merged_tp, newline="\n")
                elif live.text_patch.exists():
                    live.text_patch.unlink()
                # SURGICAL revert (itemtext.revert_splice) -- same contract as the BattlePatch fragment above,
                # LOCKED the same way; a timeout PROPAGATES (the prelude checks the exit code).
                tp_revert_code = (
                    '\nfrom ff9mapkit.content import itemtext as _itm'
                    '\nfrom ff9mapkit.fsutil import atomic_write_text as _awt, locked_sidecar as _lsc'
                    '\n_tpb = BK/f"TextPatch.txt.preDEPLOY.{STAMP}"'
                    '\nwith _lsc(live.text_patch):'
                    '\n    _tpn = _itm.revert_splice(live.text_patch.read_text(encoding="utf-8") if live.text_patch.exists() else "",'
                    f'\n                             _tpb.read_text(encoding="utf-8") if _tpb.exists() else "", {FID})'
                    '\n    if _tpn: _awt(live.text_patch, _tpn, newline="\\n")'
                    '\n    elif live.text_patch.exists(): live.text_patch.unlink()')
    except FileLockTimeout as _lke:
        _abort(f"!! {_lke}\n"
               f"!! NOT splicing the [[item_text]] block into {live.text_patch} -- the field is deployed but "
               f"its item text is NOT. Re-run this deploy once the other writer finishes.")
    if tp_revert_code and _built_tp:
        print(f"  + TextPatch.txt (item name/desc, merged under field-{FID} markers; RELAUNCH to apply)")
    # last live write done -- release the folder lock before the ledger + guards (they live OUTSIDE the folder,
    # and the generated revert below is only WRITTEN here, into the reverts dir; it takes the lock itself when RUN).
    _folder_lock.close()
    print(f"deployed {name} -> field {FID} (reachable via the New-Game auto-warp)")

    # deploy LEDGER (diagnostics only, never load-bearing -- record() swallows filesystem failures). Written
    # beside Memoria.ini, OUTSIDE every mod folder, so a deploy_campaign rmtree can't erase the history. What
    # it buys: `ff9mapkit doctor` reconciles this against the live DictionaryPatches, so a registration that
    # later VANISHES names the checkout + time that put it there -- the thing the 2026-07-18 field-4003 hunt
    # had no way to learn (a retired line and a lost line are the same absent line).
    from . import deploylog as _dlog
    _dlog.record(GAME, _dlog.DEPLOYED, FID, MOD_FOLDER, checkout=checkout, note=f"{name} <- {TOML.name}")

    # The game's mod list, before the guards below, which read it. A redeploy finds its folder there and changes nothing:
    # its undo then takes back what the deploy before it had done, whose own undo is gone.
    listed = _modlist.switch_on(GAME, [MOD_FOLDER], leave=no_mod_list, backups_dir=BK, stamp=STAMP)
    if listed.changes:
        print("\n".join([*_modlist.told(listed), _modlist.RESTART]))
    unlist = _modlist.undo_code(_modlist.record(listed, GAME, shared=True, fresh=fresh_folder) or listed_before, GAME, BK)
    from .deploy import share_songs, songs_missing_warning
    share_songs(GAME, [MOD_FOLDER], listed, backups_dir=BK, stamp=STAMP, out=print)

    # The generated revert script is authored by ff9mapkit.reverttmpl.build_revert_script (extracted so it is
    # unit-testable): every DATA value below is injected as a repr() literal, so a path/name can never break -- let
    # alone inject into -- the generated script; the *_revert_code fragments are trusted generated code spliced in
    # verbatim (they dedent out of the `for L in LANGS` loop and run once after it).
    revert = _revert.build_revert_script(
        game=GAME, kit=KIT, backup_dir=BK, stamp=STAMP, mod_folder=MOD_FOLDER, fid=FID, name=name,
        fbg=FBG, text_block=text_block, repo=checkout,
        mint_ids=mint_ids, mint_anim_keys=mint_anim_keys, mes_blocks=message_blocks, mes_fresh=mes_fresh,
        scene_kept=scene_kept, built=(_stamp.read(live.root) or {}).get("built_utc"),
        csv_revert_code=csv_revert_code, bp_revert_code=bp_revert_code,
        tp_revert_code=tp_revert_code, fork_revert_code=fork_revert_code) + unlist
    (OUT / f"revert_deploy_{FID}.py").write_text(revert, encoding="utf-8", newline="\n")    # per-id revert
    (OUT / "revert_deploy.py").write_text(revert, encoding="utf-8", newline="\n")            # generic = latest deploy
    report["revert"] = OUT / f"revert_deploy_{FID}.py"
    print(f"revert: {OUT / ('revert_deploy_%d.py' % FID)}  (or revert_deploy.py for the latest)")

    # text-block guard, BOTH axes: (1) a HIGHER-priority Memoria.ini FolderNames folder also defines this field's
    # .mes block -> the engine renders THAT folder's text, not ours (the shared-1073 collision); (2) the block is a
    # REAL FF9 location's -> we overwrite the shipping game's own dialogue (the base game is in the engine's
    # cumulative text merge, so this needs no stacking at all). A VERBATIM fork re-ships its donor's own text on the
    # donor's own block, so it is exempt from (2) -- the overwrite is a byte-identical no-op. So is a deploy that
    # copied no .mes for the block (mes_written empty): nothing of ours enters the merge.
    try:
        from .deploystack import check_text_block_shadow, shadow_warning, donor_block_for
        # The exemption is the DONOR'S OWN BLOCK, not "is a fork": a fork left on the kit default really does
        # overwrite Black Mage Village, and a --native/BG-borrow fork (recorded as source_field/borrow_field,
        # NOT verbatim_eb) is just as entitled to its donor's block as a verbatim one.
        _donor_block = donor_block_for(proj.raw)
        _warn = shadow_warning(
            check_text_block_shadow(GAME, MOD_FOLDER, text_block,
                                    verbatim_blocks=() if _donor_block is None else {_donor_block},
                                    writes_mes=bool(mes_written)),
            MOD_FOLDER)
        if _warn:
            print(f"\n  !! {_warn}")
    except Exception as _ge:
        # a guard failure must never break a deploy -- but it must never be SILENT either: a swallowed
        # crash here disables the text-shadow warning layer forever (a check that cannot fail). The
        # check functions already handle a missing/odd Memoria.ini themselves; reaching this line means
        # the guard itself is broken.
        print(f"  (text-shadow guard unavailable -- fix it, the shadow is now UNCHECKED: {_ge})")

    # tile-size guard: a fork's art packed for the other tile size (made with / without Moguri Mod) draws scrambled
    from .deploystack import tile_size_warning
    _ts = tile_size_warning(GAME, tmp / "mod")
    if _ts:
        print(f"\n  !! {_ts}")

    # id-collision guard: this field id ALSO registered (as a FieldScene/BattleScene) by another stacked FolderNames
    # folder collides in the GLOBAL FF9DBAll.EventDB -> one side loads the wrong .eb -> black screen (the 30011 vs
    # -bb CAMKEYS bug). A loud WARN (not abort) -- single-field test deploys are iterative. The very same room in
    # another folder (its campaign or journey was deployed too) is no collision: the higher folder's copy shows.
    try:
        from .deploystack import check_id_collisions, id_collision_warning, same_rooms, same_rooms_note
        _same = same_rooms(GAME, MOD_FOLDER, {FID: ("FieldScene", *names)})
        _iw = id_collision_warning(check_id_collisions(GAME, MOD_FOLDER, {FID}, same=_same), MOD_FOLDER)
        if not hub.other:                      # the hub's room: said above, with the folder to use
            if _iw:
                print(f"\n  !! {_iw}")
            if _hidden := _not_shown(GAME, MOD_FOLDER, FID, names):
                print(f"\n  !! This change does not show: {_hidden}")
            elif _same and _same[0].relation == "ambiguous":
                print("\n  note: " + same_rooms_note(_same, MOD_FOLDER).replace("\n", "\n  note: "))
    except Exception as _ge:
        print(f"  (id-collision guard unavailable -- fix it, collisions are now UNCHECKED: {_ge})")

    # A battle that nothing in the game has breaks off with an error while it loads. A room deployed alone brings none.
    try:
        from .deploystack import battles_missing
        for _n in battles_missing(tmp / "mod", GAME, list(listed.after.names)):
            print(f"\n  !! This room starts battle {_n}, and no mod in the game's list has it. Deploy its battle.toml too "
                  f"(`ff9mapkit battle-deploy`): a battle that nothing in the game has breaks off with an error while it "
                  f"loads.")
    except Exception as _ge:
        print(f"  (battle check unavailable -- fix it, a missing battle is now UNCHECKED: {_ge})")

    try:                                                     # ... and a song that nothing in the game has is silence
        from .deploystack import songs_missing
        if _quiet := songs_missing_warning(songs_missing(tmp / "mod", GAME, [MOD_FOLDER, *listed.after.names]),
                                           "no mod in the game's list has"):
            print("\n  !! " + _quiet)
    except Exception as _ge:
        print(f"  (song check unavailable -- fix it, a missing song is now UNCHECKED: {_ge})")

    # 3DModel-id guard: a minted `3DModel <id>` this deploy registers (mint_lines) that another stacked
    # FolderNames folder ALSO registers collides in the GLOBAL FF9BattleDB.GEO -- a DIFFERENT DB from EventDB,
    # so the guard above cannot see it (and must not: the mint band 6000+ overlaps the field band 4000-9899, so
    # a 3DModel id equal to a foreign FieldScene id is routine, NOT a collision). A shared GEO id maps to ONE
    # name -> the loser's [[mint]]/[[npc]]/skin loads the WRONG model. Same loud-WARN contract as above.
    try:
        from .deploystack import check_model_id_collisions, model_id_collision_warning
        _geo_ids = {int(i) for i in mint_ids}
        if _geo_ids:
            _mw = model_id_collision_warning(check_model_id_collisions(GAME, MOD_FOLDER, _geo_ids, root=tmp / "mod"),
                                             MOD_FOLDER)
            if _mw:
                print(f"\n  !! {_mw}")
    except Exception as _ge:
        print(f"  (3DModel-id guard unavailable -- fix it, model-id collisions are now UNCHECKED: {_ge})")

    # CSV-shadow guard: the starting bag (InitialItems.csv) is read HIGHEST-PRIORITY-WINS, so deploying it into a
    # folder a HIGHER-priority FolderNames folder also ships silently drops it. (ShopItems/DefaultEquipment MERGE,
    # so they don't whole-file-shadow.) Only check the ones this deploy actually shipped.
    try:
        from .deploystack import check_csv_shadow, HIGHEST_WINS_CSVS
        for _label, _live, _had in csv_reverts:
            for _rel in HIGHEST_WINS_CSVS:
                if _rel.rsplit("/", 1)[-1].lower().startswith(_label.lower()):
                    _cw = check_csv_shadow(GAME, MOD_FOLDER, _rel)
                    if _cw:
                        print(f"\n  !! {_cw}")
    except Exception as _ge:
        print(f"  (csv-shadow guard unavailable -- fix it, the shadow is now UNCHECKED: {_ge})")

    if listed.problem:
        print("\n" + "\n   ".join(_modlist.by_hand(listed)))
    print(f"\n=== Reach it in-game: ~ -> debug menu -> Warp to field {FID} "
          f"(or New Game, if the auto-warp targets {FID}). ===")
    report.update(ok=True, rc=0)
