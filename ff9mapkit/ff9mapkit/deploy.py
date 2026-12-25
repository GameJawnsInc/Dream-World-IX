"""Multi-field DEPLOY -- install a built campaign (and, later, a journey) into the live game.

This is the package home of the orchestration that ``tools/deploy_campaign.py`` / ``tools/deploy_journey.py``
drive (now thin shims) and the installed ``ff9mapkit deploy-campaign`` / ``deploy-journey`` CLI calls. The
BUILD + collision + link + merge logic already lives in :mod:`campaign` / :mod:`journey` / :mod:`deploystack`;
what was repo-only is the deploy *orchestration*: ONE set-wide snapshot of the mod folder + a WHOLESALE replace
with the built dist (the install_tworoom model, NOT a per-id DictionaryPatch merge), New-Game wiring (via
:mod:`newgame`, a direct call -- no subprocess), start-state CSV promotion, and a single reversible
``revert_*.py``.

The caller supplies ``backups_dir`` + ``reverts_dir`` (where the snapshot + revert script go), so the dev loop
writes into ``backups/`` + ``tools/scroll_out/`` while an installed copy uses a per-user cache. Mechanism +
gotchas: CLAUDE.md §3/§4, memory ``project-ff9-new-game-entry``.
"""
from __future__ import annotations

import datetime
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

from . import campaign as C
from . import deploystack as DS
from . import dictpatch as DP
from . import fsutil
from . import campaignbattles
from . import hubroom
from . import modlist
from . import newgame
from . import stamp as _record
from .config import ConfigError, LANGS, ModLayout, find_game_path
from .stamp import JOURNEY_NAME


def _regs_wiped(live, dist_root, taken_out=()) -> list:
    """The DictionaryPatch registrations a wholesale replace of ``live`` (a :class:`ModLayout`) with
    ``dist_root`` would silently drop -- present in the live folder, absent from the dist. A safety net for the
    ``model-anim-new``-between-deploys footgun and, since 2026-07-18, for a co-resident field's ``FieldScene``
    line: several checkouts deploy into ONE mod folder, and an id this install de-registers black-screens.

    NOT "foreign", and there is no ``owned`` predicate to make it so. An earlier docstring claimed the campaign
    owns every id in the dist BY CONSTRUCTION so anything left is foreign by definition -- true of the ids the
    dist STILL carries, false of the ones it USED to. Drop a member from ``campaign.toml`` (or just delete a
    member's ``[field] location``) and re-deploy: the live folder carries a registration from the previous
    install that this dist does not, and the campaign owned it. Nothing on disk records WHO registered a line
    (that is incident 2 in one sentence), so this function reports the FACT -- these registrations are about to
    go -- and :func:`_wiped_regs_warning` states both readings instead of asserting one. FieldScene is matched
    on ``(directive, id)``, so a re-deploy that merely rewrites its own fields' lines still reports nothing.

    ``taken_out`` = ``(field id, name)`` of the rooms whose rows in a campaign.toml say ``removed = true``: that is
    the record, and a line with both of them is not reported."""
    live_dp = live.dictionary_patch
    dist_dp = Path(dist_root) / "DictionaryPatch.txt"
    if not live_dp.exists():
        return []
    before = live_dp.read_text(encoding="utf-8-sig").splitlines()          # -sig: a Notepad BOM must not hide line 1
    after = dist_dp.read_text(encoding="utf-8-sig").splitlines() if dist_dp.exists() else []
    known = {(str(i), n) for i, n in taken_out}
    gone = {p[1] for p in map(str.split, before) if len(p) > 4 and p[0] == "FieldScene" and (p[1], p[4]) in known}
    return DP.foreign_registrations_dropped(
        before, after, owned=lambda ln: ln.split()[0] in ("FieldScene", "LocationName") and ln.split()[1] in gone)


def _wiped_regs_warning(lost: list, dist_word: str = "built dist") -> str:
    """The warning for a wholesale install's dropped registrations -- shared by the campaign and journey call
    sites, and a function (not an inline string) so a test can hold it to what it may and may not claim.

    IT MUST NOT NAME AN OWNER. The predecessor asserted that a dropped ``FieldScene`` "belongs to ANOTHER
    session's field co-resident in this folder" and told the user to re-deploy it. On the routine edit -- drop
    a member from the campaign, change ``id_base``, install a different campaign into a folder that held one
    before -- that names the author's own deliberately-retired field and prescribes undoing their intent. The
    guard cannot tell the two apart, because the ambiguity IS the root cause (2026-07-18: a retired
    registration and a lost one are byte-identical, a line that is not there). So state the fact, give both
    readings, and give the action for each."""
    return (f"WARNING: this wholesale install DROPS DictionaryPatch registration(s) the live folder has and "
            f"the {dist_word} does not. Nothing on disk records who registered them, so there are two "
            f"readings and this guard cannot tell them apart: (a) YOURS, retired -- a member you removed from "
            f"this campaign, a changed `id_base`, or a different campaign installed over this folder; nothing "
            f"to do. (b) ANOTHER checkout's, deployed into this same shared folder -- re-deploy it from that "
            f"checkout NOW: an unregistered `FieldScene <id>` makes the engine load a null .eb and the field "
            f"BLACK-SCREENS in game with no error, and a lost 3DModel/3DModelAnimation (e.g. a "
            f"`model-anim-new` clip added since the last deploy) is a missing model/clip. Reversible via the "
            f"snapshot. Dropped:\n" + "\n".join(f"       {ln}" for ln in lost))


def _songs_wiped(live_root, dist_root) -> str:
    """The warning for the songs that a wholesale replace of ``live_root`` takes out and ``dist_root`` does not have: those
    that somebody added there by hand. A room's own song goes with its room. ``""`` = none."""
    from . import sound
    gone = [f"{kind.replace('music', 'song').replace('sfx', 'sound')} {e['id']}" for kind in sound.MINT_ID_BASE
            for have in [{e["id"] for e in sound.songs_at(dist_root, kind)}] for e in sound.songs_at(live_root, kind)
            if e["id"] not in have and sound.room_of(e) is None
            and (Path(live_root) / sound.override_rel_path(e["resource_id"])).is_file()]
    return (f"This deploy replaces the whole folder and takes {', '.join(gone)} out of it. If you put that there with "
            f"`audio-import`, give it to the room that plays it: [music] file = \"...\". If it is the song of a room that an "
            f"older version of the kit built, there is nothing to do: it has the room's number now." if gone else "")


def _song_and_model_warnings(game, folder, root, order) -> list:
    """What a deploy of the built mod at ``root`` says of its models and songs, beside the other folders of the list: a
    model whose number is another one's there, and a song that is asked for and that nothing brings."""
    out = [DS.model_id_collision_warning(
        DS.check_model_id_collisions(game, folder, DS.model_ids_at(root), folder_names=order, root=root), folder)]
    return [w for w in (*out, songs_missing_warning(DS.songs_missing(root, game, order))) if w]


def songs_missing_warning(missing: dict, there: str = "neither this mod nor another one in the game's list has") -> str:
    """What is said of :func:`ff9mapkit.deploystack.songs_missing`; ``""`` for none."""
    return "\n".join(f"{', '.join(who[:3])}{f' and {len(who) - 3} more' if len(who) > 3 else ''} "
                     f"{'plays' if len(who) == 1 else 'play'} {'song' if kind == 'music' else 'sound'} {n}, which {there}: it "
                     f"would be silent there. For a song that belongs to a room, say [music] file = \"...\" in it."
                     for (kind, n), who in sorted(missing.items()))


def share_songs(game, folders, listed, *, backups_dir, stamp, out) -> None:
    """After a deploy into ``folders``: the song lists of the game's mods (:func:`ff9mapkit.sound.share_lists`). ``listed`` =
    what the deploy did to the mod list. A folder that is not in it yet counts as the highest, where it will be put."""
    from .sound import share_lists
    order = list(listed.after.names)
    share_lists(game, [*(f for f in folders if f not in order), *order], backups_dir=backups_dir, stamp=stamp, out=out)


# Start-state learn lists (a FILE SET) read highest-priority-wins -> promoted alongside the start CSVs.
_PRESET_STEMS = {"Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant", "Cinna1",
                 "Cinna2", "Marcus1", "Marcus2", "Blank1", "Blank2", "Beatrix1", "Beatrix2", "StageZidane",
                 "StageCinna", "StageMarcus", "StageBlank"}


class DeployError(Exception):
    """A fatal misconfiguration (e.g. a prebuilt dist with no sibling manifest). Callers map it to exit 2."""


def _emit(verbose: bool):
    """Return ``(out, err)`` print functions -- real prints when verbose, no-ops otherwise."""
    if verbose:
        return print, (lambda *a, **k: print(*a, file=sys.stderr, **k))
    noop = lambda *a, **k: None       # noqa: E731
    return noop, noop


# --------------------------------------------------------------------------- pure helpers (portable)
def expected_dist_summary(plan, mod_folder=None) -> list[str]:
    """What the installed mod will contain, derived from the manifest (no build needed) -- for the dry-run.
    ``mod_folder`` is the folder it installs into (the install renames ModDescription.xml for it); None = the
    campaign's own."""
    scene_members = [m.name for m in plan.members if m.mode in ("native", "editable")]
    ids = [m.new_id for m in plan.members]
    battles = [b.name if b.number is None else f"{b.name} {b.number}" for b in campaignbattles.listed(plan)]
    return [
        f"DictionaryPatch.txt  -- {len(ids)} FieldScene lines (ids {min(ids)}..{max(ids)})",
        f"EVT_<name>.eb.bytes  -- 7 langs x {len(plan.members)} members",
        f"FieldMaps/FBG_*      -- {len(scene_members)} member scene dir(s)" + (
            f" ({', '.join(scene_members)})" if scene_members else ""),
        *([f"battles              -- {len(battles)} ({', '.join(battles)})"] if battles else []),
        "ModDescription.xml   -- InstallationPath = " + (mod_folder or plan.mod_folder),
    ]


def resolve_entry(plan, entry_arg) -> int:
    """The New-Game target = the entry member's NEW field id. ``entry_arg`` may be a member NAME, an int id,
    or None (-> the manifest's entry_field, else the first member)."""
    by_name = {m.name: m for m in plan.members}
    if entry_arg is not None and str(entry_arg) != "":
        if str(entry_arg) in by_name:
            return by_name[str(entry_arg)].new_id
        try:
            return int(entry_arg)
        except ValueError:                       # a mistyped member name was a ValueError traceback
            raise DeployError(f"--entry {entry_arg!r} is not a member of this campaign; its members are: "
                              + ", ".join(by_name)) from None
    if plan.entry_name in by_name:
        return by_name[plan.entry_name].new_id
    if not plan.members:
        raise DeployError("campaign has no members; nothing to enter")
    return plan.members[0].new_id


def folder_order(game) -> list:
    """The Memoria.ini ``FolderNames`` priority list (highest first), or ``[]`` when it can't be read."""
    ini = Path(game) / "Memoria.ini"
    if not ini.is_file():
        return []
    return DS.parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore"))


def _named(names, most=4) -> str:
    """``A, B and C``; of many the first ones, and how many more there are."""
    if len(names) > most:
        names = [*names[:most - 1], f"{len(names) - most + 1} more"]
    return " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def _stops(apply) -> str:
    """How a deploy says that it goes no further, or a dry run that the deploy would not."""
    return "ABORT (no game files touched)" if apply else "--apply would stop here"


def copies_in(game, own=()) -> "_record.Copies":
    """What the game has of the kit's mods: the folders that it loads, and ``own``, the ones that a deploy replaces."""
    found = {f: _record.members(Path(game) / f) for f in ([*folder_order(game), *own] if game is not None else ())}
    return _record.Copies({f: rows for f, rows in found.items() if rows}, tuple(own), "in the game")


def in_the_game() -> "_record.Copies":
    """:func:`copies_in` this computer's game, for something that is not deployed now."""
    return copies_in(_game_or_none())


def moved_numbers(made, game, own, *, last=()) -> str:
    """Why installing the rooms of ``made`` (a stamp, :mod:`ff9mapkit.stamp`) has to be asked for: saves know them by other
    numbers. Those saves were made with what the game has of these rooms now, in whichever folder. ``own`` = the mod folders
    that the deploy replaces. ``last`` = ``[(a folder that the build is about to write, the stamp it gets)]``: its last
    build may have gone to players, and never into this game. ``""`` = nothing moves."""
    there, where = _record.rooms_in(copies_in(game, own), made["members"])
    moved = _record.moved(made["members"], there)
    if moved.blocking:
        rooms = {name for name, _was, _now in (*moved.moved_flags, *moved.moved_story, *moved.other_story)}
        where = dict.fromkeys(place for place, m in zip(where, made["members"]) if m["name"] in rooms)
        return moved.refusal(f"{_record.GAMES}, in {_named([*where])}", "game")
    for folder, new in last:
        moved = _record.diff(_record.read(folder), new)
        if moved.blocking:
            return moved.refusal(f"the last build in {folder}", folder)
    return ""


def resolve_highest_folder(order, override) -> str:
    """The folder start-state CSVs should be promoted into: the explicit override, else the highest-priority
    FolderNames folder, else the canonical primary ``FF9CustomMap`` (when the stack can't be read)."""
    return override or (order[0] if order else "FF9CustomMap")


def is_dist_dir(p) -> bool:
    p = Path(p)
    return p.is_dir() and (p / "DictionaryPatch.txt").is_file() and (p / "ModDescription.xml").is_file()


def render_revert_campaign(live_root, snap, warp_revert, name, stamp, csv_reverts=None) -> str:
    """Text of revert_campaign.py: full-restore the mod folder + (if the warp ran) undo the shared FF9CustomMap
    New-Game patch + (if start-state CSVs were promoted) restore/remove those. ``csv_reverts`` =
    ``[(dst, backup_or_None), ...]`` (a backup => restore; None => the CSV was newly created => delete it)."""
    live_root, snap = Path(live_root), Path(snap)
    # the campaign NAME is toml-derived free text -- it enters the generated script only as a repr()
    # literal, never raw inside a docstring/print (the reverttmpl contract: raw interpolation of a
    # toml-derived string into generated code is arbitrary-code-execution-on-revert waiting for one
    # odd character).
    lines = [
        '"""Revert a campaign deploy: restore the mod folder + undo the New-Game warp."""',
        "import shutil",
        "from pathlib import Path",
        f"CAMPAIGN = {str(name)!r}",
        f"STAMP = {str(stamp)!r}",
        f"live = Path(r{str(live_root)!r})",
        f"snap = Path(r{str(snap)!r})",
        "if snap.is_dir():",
        "    shutil.rmtree(live, ignore_errors=True)",
        "    shutil.copytree(snap, live)",
        '    print("restored", live)',
        "else:",
        '    print("WARNING: snapshot missing -- left", live, "untouched:", snap)',
    ]
    if warp_revert is not None:
        lines += [
            "import runpy",
            f"warp_revert = Path(r{str(warp_revert)!r})",
            "if warp_revert.is_file():",
            '    runpy.run_path(str(warp_revert), run_name="__main__")',
            '    print("undid New-Game warp")',
        ]
    if csv_reverts:
        lines += ["CSV_REVERTS = ["]
        lines += [f"    ({dst!r}, {bkp!r})," for dst, bkp in csv_reverts]
        lines += [
            "]",
            "for _dst, _bkp in CSV_REVERTS:",
            "    _dst = Path(_dst)",
            "    if _bkp is None:",
            "        if _dst.exists(): _dst.unlink(); print('removed promoted', _dst)",
            "    elif Path(_bkp).is_file():",
            "        shutil.copyfile(_bkp, _dst); print('restored promoted', _dst)",
            "    else:",
            "        print('WARNING: backup missing -- left', _dst, 'as-is:', _bkp)",
        ]
    lines += ['print("reverted campaign", CAMPAIGN, STAMP)', ""]
    return "\n".join(lines)


def wire_new_game_after_install(game, entry_id, mod_folder, *, backups_dir, reverts_dir, out, verbose):
    """Wire New Game to ``entry_id`` after a wholesale campaign install -- retarget the live field-70
    override, or RECREATE it from stock when none exists. Returns the warp revert path to chain into
    ``revert_campaign.py``, or ``None``.

    THE STANDING TRAP, closed at its call site: a wholesale replace WIPES a field-70 override living in
    the very folder it reinstalls (the typical opening-campaign flow), and ``newgame.retarget`` can only
    edit an override that still exists -- so every opening re-deploy ended with a WARNING and a manual
    law ("re-run tools/wire_newgame_from_stock.py <id>", CLAUDE.md par.5) that cost a playtest whenever it
    was forgotten. ``found == 0`` is exactly the wiped/fresh case -> recreate FROM STOCK into the folder
    just installed. The wire's own revert is deliberately NOT returned in that case: the created files
    live inside ``mod_folder``, so the campaign's snapshot restore already undoes them -- chaining the
    wire revert AFTER the snapshot restore would delete the snapshot's own restored override."""
    out(f"wiring New Game: field-70 override -> Field({entry_id})")
    res = newgame.retarget(game, entry_id, also=[mod_folder], backups_dir=backups_dir, reverts_dir=reverts_dir,
                           verbose=verbose)
    # an override left in a folder that the game does not load any more is no New Game entry: the campaign needs its own
    have = newgame.entries(game)
    stale = have and not any(loaded or f.casefold() == str(mod_folder).casefold() for f, _field, loaded in have)
    if res["ok"] and not stale:
        return res["revert"]
    if res.get("error"):                                  # the entry itself (an --entry nobody deployed)
        out(f"  WARNING: New Game was not changed: {res['error']}. The campaign is installed.")
        return None
    if stale or res.get("found", 0) == 0:
        out((f"  the only field-70 override is in {have[0][0]}, which Memoria.ini does not load " if stale else
             f"  no live field-70 override found (a wholesale replace wipes one living in '{mod_folder}') ")
            + f"-> recreating it FROM STOCK in '{mod_folder}'")
        try:
            wres = newgame.wire_from_stock(game, entry_id, mod_folder=mod_folder, also=[mod_folder],
                                           backups_dir=backups_dir, reverts_dir=reverts_dir, verbose=verbose)
        except Exception as e:                            # noqa: BLE001 -- the fallback must not fail the install
            wres = {"ok": False, "error": str(e)}
        if wres.get("ok"):
            out(f"  New Game wired from stock -> Field({entry_id})  (undone by the folder snapshot on revert)")
        else:
            out("  WARNING: could not recreate the field-70 override from stock"
                + (f" ({wres.get('error')})" if wres.get("error") else "")
                + f". The campaign is installed; wire New Game by hand "
                  f"(tools/wire_newgame_from_stock.py {entry_id}), or reach the chain via ~ -> Warp.")
        return res["revert"]
    out("  WARNING: field-70 override copies exist but none could be wired to the expected target -- New "
        "Game NOT wired (a corrupt/non-opening override, or one reshaped away from stock 70's warp so its "
        "ambient handoff cannot be set?). The campaign is installed; wire New Game by hand "
        f"(tools/wire_newgame_from_stock.py {entry_id}), or reach the chain via ~ -> Warp.")
    return None


def _new_game_entry(root) -> tuple:
    """``(field, {path: bytes})`` of the New Game entry in the mod folder ``root``, for whoever is about to replace it."""
    return newgame.entry_target(root), {p: p.read_bytes() for p in newgame.override_paths(root) if p.is_file()}


def _keep_new_game(game, folder, entry, out) -> None:
    """Put the ``entry`` (:func:`_new_game_entry`) back into the ``folder`` that was replaced around it. A journey's
    deploy without ``--newgame`` said "New Game UNCHANGED" while the entry went with the old folder: after the second
    deploy of a hub, New Game went to the stock opening, or wherever the next folder sends it."""
    target, files = entry
    problem = newgame.target_problem(game, target, also=[folder]) if target is not None else None
    if problem:
        out(f"  !! New Game went to field {target} until now, and does not any more: {problem}.")
        return
    for p, data in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def _new_game_now(game, entry_id, entry_name, *, no_warp) -> str:
    """Where New Game goes at the end of a campaign deploy, read back from the game's folders: the wiring only warns when
    it cannot do its part, and the closing line promised the campaign's first room all the same."""
    if no_warp:
        return "New Game is unchanged"
    have = newgame.entries(game)
    if not any(field == entry_id for _folder, field, _loaded in have):
        return "New Game was NOT changed (the WARNING above says why)"
    first = next(((folder, field) for folder, field, loaded in have if loaded), None)
    if first is not None and first[1] != entry_id:            # another mod's opening: the kit does not replace it
        return f"New Game goes to {entry_name} (field {entry_id}) once its folder is loaded before {first[0]}"
    return f"New Game now lands in {entry_name} (field {entry_id})"


# --------------------------------------------------------------------------- campaign deploy
def deploy_campaign(target, *, game=None, mod_folder=None, entry=None, apply=False,
                    allow_artless=False, no_warp=False, allow_name_collision=False, allow_id_collision=False,
                    flag_base=None, own_text_blocks=False, no_promote_csv=False, promote_csv_to=None, out_dist=None,
                    allow_reflow=False, allow_link_wipe=False, joined=None, journey_step=None, no_mod_list=False,
                    backups_dir, reverts_dir, verbose=True) -> dict:
    """Reversibly install a built campaign mod into ``<game>/<mod_folder>`` + wire New Game to its entry.

    SAFE BY DEFAULT: with ``apply=False`` it lints + prints the plan + collision preview and touches nothing.
    With ``apply=True`` it builds (unless ``target`` is a prebuilt dist dir), runs the name/id/text-shadow
    guards, snapshots the live folder to ``backups_dir``, wholesale-replaces it with the dist, puts the folder into the
    game's mod list (:mod:`ff9mapkit.modlist`, unless ``no_mod_list``), retargets the field-70 New-Game override (unless
    ``no_warp``), promotes start-state CSVs to the highest folder, and writes ``revert_campaign.py`` into
    ``reverts_dir``. Returns a report dict with ``rc`` (0 ok / 2 abort) + ``revert``. Raises :class:`DeployError` on a
    fatal misconfiguration. ``joined`` = the journey it is deployed for (:func:`ff9mapkit.campaign.build_campaign`).
    ``journey_step`` = the journey's own deploy does it, and this is the mod list as that one will leave it: it changes the
    list itself, has said where else the rooms are, and promises to leave New Game as it is."""
    out, err = _emit(verbose)
    game = Path(game) if game is not None else find_game_path()
    backups_dir, reverts_dir = Path(backups_dir), Path(reverts_dir)
    target = Path(target)
    report: dict = {"ok": False, "rc": 2, "applied": False, "mod_folder": mod_folder,
                    "entry_id": None, "entry_name": None, "members": 0, "revert": None, "warp_revert": None}

    # --- load the plan (from a prebuilt dist's sibling manifest, or the manifest itself) ---
    if is_dist_dir(target):
        manifest = target.parent / "campaign.toml"
        if not manifest.is_file():
            raise DeployError(f"prebuilt dist {target} has no sibling campaign.toml; pass the manifest instead")
        plan = C.load_campaign(manifest)
        prebuilt_dist = target
    else:
        plan = C.load_campaign(target)
        prebuilt_dist = None

    # No folder given = the campaign's OWN (its manifest's mod_folder, as the Workspace deploys it). The CLI
    # used to pass the root default FF9CustomMap, so `build-all`'s printed "Next: deploy-campaign ... --apply"
    # wholesale-replaced the shared folder instead of the campaign's.
    if mod_folder is None:
        mod_folder = plan.mod_folder or "FF9CustomMap"
        report["mod_folder"] = mod_folder
    entry_id = resolve_entry(plan, entry)
    entry_name = next((m.name for m in plan.members if m.new_id == entry_id), str(entry_id))
    live_root = game / mod_folder
    member_ids = sorted(m.new_id for m in plan.members)
    listed, unlist = modlist.plan(game, [mod_folder], leave=no_mod_list), ""
    order = list(listed.after.names) if journey_step is None else journey_step
    highest = resolve_highest_folder(order, promote_csv_to)
    will_promote = (not no_promote_csv) and (not no_warp) and (highest != mod_folder)
    report.update(entry_id=entry_id, entry_name=entry_name, members=len(plan.members))

    # --- lint (offline; aborts on structural errors) ---
    errors, warnings = C.lint_campaign(plan, target.parent, joined=joined, game=game)
    for w in warnings:
        out("  warn:", w)
    if errors:
        err("campaign lint FAILED:")
        for e in errors:
            err("  error:", e)
        return report

    # --- the plan (always printed) ---
    out(f"campaign '{plan.name}'  ->  mod folder '{mod_folder}'  ({live_root})")
    out(f"  members: {len(plan.members)}  ids {member_ids[0]}..{member_ids[-1]}")
    out(f"  New Game entry: {entry_name} (field {entry_id})")
    route = f"New Game -> field 70 override -> Field({entry_id})  (direct retarget)"
    out(f"  route: {'(skipped --no-warp)' if no_warp else route}")
    out("  dist will contain:")
    for line in expected_dist_summary(plan, mod_folder):
        out("    " + line)
    if no_promote_csv:
        csv_note = "skipped (--no-promote-csv)"
    elif no_warp:
        csv_note = "in place (--no-warp: this campaign doesn't claim New Game)"
    elif highest == mod_folder:
        csv_note = f"in place (the game reads '{mod_folder}' first)"
    else:
        csv_note = (f"will PROMOTE to highest folder '{highest}' (reversible; single-owner -- "
                    f"clobbers that folder's prior start-state)")
    out(f"  start-state CSVs: {csv_note}")
    if not apply:
        for line in modlist.told(listed, done=False):
            out(f"  {line}")
    rooms = {m.new_id: ("FieldScene", C.built_name(target.parent, m), *m.was) for m in plan.members}
    rooms |= {n: ("BattleScene", name) for n, name in campaignbattles.numbers(plan, target.parent).items()}
    same = DS.same_rooms(game, mod_folder, rooms, folder_names=order)
    cwarn = DS.name_collision_warning(
        DS.check_name_collisions(game, mod_folder, DS.script_names(rooms), set(),
                                 folder_names=order, same=same), mod_folder)
    if cwarn:
        out("  !! " + cwarn.replace("\n", "\n     "))
    if same and not apply:
        out("  " + _say_same(same, mod_folder).replace("\n", "\n  "))
    out("  name check: EVT names checked now vs the FolderNames stack; FBG scene names are also verified at "
        "--apply (vs the built dist), so --apply may catch a collision a clean dry-run did not.")
    out("  text-shadow check: each member's dialogue .mes block is verified at --apply (vs the built dist).")
    if journey_step is None and (whole := _in_a_whole_hub(game, plan, mod_folder, same)):
        if not allow_name_collision:
            err(f"\n{_stops(apply)}: {whole}")
            return report
        out(f"  warn: {whole}")
    if plan.needs_export and not allow_artless:
        err(f"REFUSING: members need in-game art (export + re-fork, or allow_artless): {plan.needs_export}")
        return report
    dist_d = prebuilt_dist or Path(out_dist or target.parent / "dist")
    from .journey import hub_with
    if journey_step is None and (hub := hub_with(target.parent)) is not None:    # the hub, without its stories
        alone = _hub_without_stories(hub, game, menu=True)
        if alone.stop and not allow_reflow:
            err(f"\n{_stops(apply)}: {alone.stop}")
            return report
        for w in alone.said:
            out("  warn:", w)
    if journey_step is None and not allow_reflow:        # (a journey has asked for all of its campaigns at once)
        made = _record.read(dist_d) if prebuilt_dist is not None else C.numbers(
            plan, target.parent, joined=joined, flag_base=flag_base, own_text_blocks=own_text_blocks)
        moved = made and moved_numbers(made, game, [mod_folder], last=[(dist_d, made)])
        if moved:
            err(f"\n{_stops(apply)}: {moved}")
            return report

    if not apply:
        out("\nDRY-RUN -- no game files touched. Re-run with --apply to install.")
        report.update(ok=True, rc=0)
        return report

    # ===================== apply: touch the game (reversibly) =====================
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

    # (1) build the dist (unless a prebuilt dist was given)
    if prebuilt_dist is not None:
        dist_root = prebuilt_dist
    else:
        from .build import BuildError
        try:
            info = C.build_campaign(target, out=dist_d, allow_artless=allow_artless, flag_base=flag_base,
                                    own_text_blocks=own_text_blocks, joined=joined, allow_reflow=allow_reflow, game=game)
        except (C.CampaignError, BuildError) as e:
            raise DeployError(f"the campaign does not build, so nothing was installed: {e}") from e
        dist_root = Path(info["out"])
        for w in info["warnings"]:
            out("  warn:", w)
    if not (dist_root / "DictionaryPatch.txt").is_file():
        raise DeployError(f"build produced no DictionaryPatch.txt at {dist_root}")

    # (1.4) these very rooms in another folder: fine, unless the game shows that folder's
    built = DS.rooms_at(dist_root)
    same = DS.same_rooms(game, mod_folder, built, folder_names=order)
    if same and journey_step is None:
        out("\n" + _say_same(same, mod_folder))
    if DS.same_rooms_hide_us(same) and not allow_name_collision:
        err("\nABORTING before install (no game files touched): the game would not show these rooms. Pass "
            "allow_name_collision to install them anyway.")
        return report

    # (1.5) authoritative name-collision check vs the BUILT dist (EVT + FBG scene names = ground truth)
    cwarn = DS.name_collision_warning(
        DS.check_name_collisions(game, mod_folder, DS.eb_names_at(dist_root), DS.scene_names_at(dist_root),
                                 folder_names=order, same=same), mod_folder)
    if cwarn:
        out("\n  !! " + cwarn)
        if not allow_name_collision:
            err("\nABORTING before install (no game files touched). Re-fork with `import-chain --name-prefix "
                "<TAG>`, or pass allow_name_collision to install anyway.")
            return report

    # (1.6) id-collision check (GLOBAL EventDB)
    ids = DS.check_id_collisions(game, mod_folder, built.keys(), folder_names=order, same=same)
    if iwarn := DS.id_collision_warning(ids, mod_folder):
        out("\n  !! " + iwarn)
        if not allow_id_collision:
            err("\nABORTING before install (no game files touched). Use ids no other stacked folder registers, "
                "or pass allow_id_collision to install anyway. " + DS.renamed_hint(ids, built))
            return report

    # (1.7) text-block COLLISION check (WARN, don't abort) -- cross-folder shadow AND vanilla overwrite.
    # `lang=None` checks every language: _dist_blocks is gathered ACROSS all LANGS, so checking it against the
    # 'us' subtree alone mismatched in both directions (a fork's per-language bodies are genuinely asymmetric).
    # Forks are exempt from the vanilla axis on their own donor's block (they re-ship that donor's own text).
    _dist_blocks = set().union(*(DS.blocks_at(dist_root, L) for L in LANGS))
    twarn = DS.text_shadow_warning(
        DS.check_text_block_shadows(game, mod_folder, _dist_blocks, lang=None, folder_names=order,
                                    verbatim_blocks=DS.fork_donor_blocks_at(dist_root)), mod_folder)
    for w in (twarn, DS.tile_size_warning(game, dist_root), DS.other_battle_maps(game, mod_folder, dist_root, order, same=same),
              *(_song_and_model_warnings(game, mod_folder, dist_root, order) if journey_step is None else ())):
        if w:
            out("\n  !! " + w)

    # (2)-(4) run under the FOLDER lock (<game>/<mod_folder>.ff9lock -- OUTSIDE the folder, so the rmtree
    # below can't delete it): a wholesale replace cannot hold the per-file sidecar locks inside a tree it
    # deletes, so without this a concurrent field deploy's LOCKED DictionaryPatch rewrite could land
    # between snapshot and rmtree and be silently destroyed -- invisible to the wiped-regs guard, which
    # compares snapshot-time state. A TIMEOUT aborts loudly below (nothing installed, nothing touched).
    warp_revert = None
    csv_reverts: list = []
    try:
        with fsutil.locked_mod_folder(live_root):
            # (2) bootstrap a fresh mod folder so the snapshot has something to copy
            live_root.mkdir(parents=True, exist_ok=True)
            live = ModLayout(live_root)
            if not live.mod_description.exists():
                live.mod_description.write_text(
                    f"<Mod>\n    <Name>{mod_folder}</Name>\n    <Author></Author>\n"
                    f"    <InstallationPath>{mod_folder}</InstallationPath>\n    <Category></Category>\n"
                    f"    <Description></Description>\n</Mod>\n", encoding="utf-8", newline="\n")
            if not live.dictionary_patch.exists():
                # O_EXCL: exactly one concurrent bootstrapper creates it. A plain check-then-write here could land
                # "" OVER a concurrent field deploy's just-merged rewrite on a brand-new folder -- the same
                # lost-line class tools/deploy_field.py's bootstrap closes (the M7 locking pass covered that
                # script but missed this twin).
                try:
                    os.close(os.open(str(live.dictionary_patch), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                except FileExistsError:
                    pass

            # (3) ONE set-wide snapshot, then (4) WHOLESALE replace (install_tworoom model)
            snap = backups_dir / f"{mod_folder}.pre-{plan.name}.{stamp}"
            snap.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(live_root, snap)
            out(f"snapshot {live_root} -> {snap}")

            # prepare the revert emitter + write a snapshot-only revert BEFORE the risky wholesale-replace below --
            # a copytree failure partway (disk full, a locked file, AV) must still leave a usable revert_campaign.py,
            # not just a naked snapshot dir the user has to restore by hand.
            reverts_dir.mkdir(parents=True, exist_ok=True)
            rev = reverts_dir / "revert_campaign.py"

            def _write_revert():
                rev.write_text(render_revert_campaign(live_root, snap, warp_revert, plan.name, stamp, csv_reverts) + unlist,
                               encoding="utf-8", newline="\n")
            _write_revert()
            report["revert"] = rev

            # dropped-registration guard: a WHOLESALE replace drops any registration the dist doesn't carry -- a clip
            # `ff9mapkit model-anim-new` wrote directly into this folder's DictionaryPatch, the FieldScene line of a
            # field ANOTHER checkout deployed into this same shared folder (2026-07-18), or a member this campaign
            # itself retired. The snapshot restores them on REVERT, but the forward install silently loses them -> WARN
            # (CLAUDE.md deploy footgun, 2026-07-08). Only reported; the wholesale replace is the campaign-owns-the-
            # folder model. The warning states both readings -- see _wiped_regs_warning on why it must not pick one.
            _lost = _regs_wiped(live, dist_root, [(m.new_id, name) for m in plan.removed
                                                  for name in (C.built_name(plan.root, m), *m.was)])
            if _lost:
                out("  !! " + _wiped_regs_warning(_lost))
            if _quiet := _songs_wiped(live_root, dist_root):
                out("  !! " + _quiet)
            # LINK RECEIPT GUARD. A journey's cross-campaign doors exist ONLY as an edit to the installed .eb --
            # no dist carries them, because the destination is another campaign's id and only the journey knows
            # it. The wholesale replace below therefore REVERTS them, silently, and the fast loop (iterate on one
            # campaign) eats the slow loop's output (assemble the journey). docs/JOURNEYS.md warns in prose; prose
            # is not a mechanism. REFUSE unless the author says otherwise -- reverting is nearly always what they
            # would have wanted to avoid, and re-running deploy-journey restores it.
            from . import linkreceipt as _lr
            _links = _lr.check(live_root)
            if _links.has_receipt and not allow_link_wipe:
                err("\nABORT (nothing installed): this folder carries journey link patches that a wholesale "
                    "replace would revert.\n" + _links.render())
                err("\n  The dist cannot contain these -- they target another campaign's ids. After deploying this "
                    "campaign, re-run `ff9mapkit deploy-journey` to re-apply them, or pass --allow-link-wipe to "
                    "install anyway and lose them until you do.")
                report["applied"] = False
                return report
            try:
                new_game = _new_game_entry(live_root) if no_warp else (None, {})
                shutil.rmtree(live_root, ignore_errors=True)
                shutil.copytree(dist_root, live_root)
                if no_warp:                                     # a dist built with --newgame carries the entry;
                    from .newgame import clear_override         # --no-warp means New Game is not this deploy's, and one
                    clear_override(live_root)                   # that the folder had stays (the hub's own campaign has it)
                    _keep_new_game(game, mod_folder, new_game, out)
                _md = ModLayout(live_root).mod_description      # the dist was built under the manifest's folder
                if _md.exists():                                # name; --mod-folder installs it under another
                    from .pack import renamed_mod_description
                    _md.write_text(renamed_mod_description(_md.read_text(encoding="utf-8-sig"), live_root.name),
                                   encoding="utf-8", newline="\n")
            except OSError as e:
                err(f"\nERROR installing dist -> {live_root}: {e}")
                try:
                    shutil.rmtree(live_root, ignore_errors=True)
                    shutil.copytree(snap, live_root)
                    err(f"Restored the pre-install snapshot from {snap} -- {live_root} is back to its prior state.")
                except OSError as e2:
                    err(f"Restoring the snapshot ALSO failed ({e2}) -- {live_root} may be left half-installed. "
                        f"Restore by hand: copy {snap} -> {live_root}, or run: py {rev}")
                _write_revert()
                return report
    except fsutil.FileLockTimeout as e:
        err(f"\nABORT (nothing installed): {e}")
        err(f"Another session's deploy/revert holds the folder lock for '{mod_folder}' -- re-run this "
            f"install once it finishes.")
        return report
    out(f"installed dist -> {live_root}  ({len(plan.members)} fields)")
    report["applied"] = True

    # (4.5) the game's mod list: before New Game, whose entry is the one in the highest folder that the game loads.
    if journey_step is None:
        listed, unlist = _switch_on(game, [mod_folder], leave=no_mod_list, backups_dir=backups_dir, stamp=stamp, out=out)
        _write_revert()
        share_songs(game, [mod_folder], listed, backups_dir=backups_dir, stamp=stamp, out=out)

    # (5) New-Game wiring: retarget the SHARED field-70 override -> the entry id, RECREATING it from stock
    #     when the wholesale replace above just wiped it (the standing trap, closed at its call site).
    if not no_warp:
        warp_revert = wire_new_game_after_install(game, entry_id, mod_folder,
                                                  backups_dir=backups_dir, reverts_dir=reverts_dir,
                                                  out=out, verbose=verbose)
    report["warp_revert"] = warp_revert

    # (5.5) promote the entry field's start-state CSVs to the HIGHEST folder so they win at New Game.
    if will_promote:
        src_l, dst_l = ModLayout(live_root), ModLayout(game / highest)
        _promote = [(src_l.initial_items_csv, dst_l.initial_items_csv, "InitialItems"),
                    (src_l.default_equipment_csv, dst_l.default_equipment_csv, "DefaultEquipment"),
                    (src_l.shop_items_csv, dst_l.shop_items_csv, "ShopItems"),
                    (src_l.leveling_csv, dst_l.leveling_csv, "Leveling")]
        _abil = src_l.abilities_csv("Zidane").parent
        if _abil.is_dir():
            for _f in sorted(_abil.glob("*.csv")):
                if _f.stem in _PRESET_STEMS:
                    _promote.append((_f, dst_l.abilities_csv(_f.stem), _f.stem))
        try:
            for src_csv, dst_csv, label in _promote:
                if not src_csv.exists():
                    continue
                dst_csv.parent.mkdir(parents=True, exist_ok=True)
                bk = None
                if dst_csv.exists():
                    bk = backups_dir / f"{label}.csv.pre-{plan.name}.{stamp}"
                    shutil.copyfile(dst_csv, bk)
                shutil.copyfile(src_csv, dst_csv)
                csv_reverts.append((str(dst_csv), str(bk) if bk else None))
                out(f"  promoted {label}.csv -> {highest}" + (" (backed up prior)" if bk else " (new)"))
        except OSError as e:
            _write_revert()
            err(f"\nERROR promoting start-state CSVs to '{highest}': {e}")
            err(f"The campaign is installed + wired but CSV promotion is INCOMPLETE. Revert with: py {rev}")
            report["revert"] = rev
            return report
        if csv_reverts:
            out(f"start-state CSVs promoted to highest folder '{highest}' (revert restores its prior copies).")
        else:
            out("(no start-state CSVs in the dist to promote -- entry field has no [start_inventory]/[[equipment]])")

    # (6) emit the single full-restore revert
    _write_revert()
    report["revert"] = rev

    # (7) the manual steps this script cannot perform
    _manual_steps(out, None if journey_step is not None else listed,
                  [f"RELAUNCH the game ONCE -- these are NEW ids ({member_ids[0]}..{member_ids[-1]}); their",
                   "FieldScene lines only register on a fresh launch (~ Reload alone won't register a new id)."],
                  f"{_new_game_now(game, entry_id, entry_name, no_warp=no_warp)}.  ~ -> Warp reaches any member.")
    out(f"Then PLAYTEST and report.   revert: py {rev}")
    report.update(ok=True, rc=0)
    return report


# --------------------------------------------------------------------------- single-field deploy
def default_field_folder(name) -> str:
    """The DEDICATED mod folder a single field installs into by default -- ``FF9CustomMap-<name>``, keeping
    the ``FF9CustomMap*`` family the install already stacks (FF9CustomMap-world, -ow). Dedicated is the whole
    point: a folder this field OWNS has nothing of anyone else's to preserve, so ``build_mod``'s complete
    output IS the correct install and no surgical per-id merge is needed."""
    slug = re.sub(r"[^A-Za-z0-9_-]", "", str(name)) or "field"
    return f"FF9CustomMap-{slug}"


def _render_field_revert(live_root, snap, stamp, name) -> str:
    """Undo a single-field install: restore the pre-install snapshot, or REMOVE the folder when the deploy
    created it. The create case is why this can't just be :func:`_render_folder_revert` -- with no snapshot
    to copy back, that one leaves the freshly-installed folder in place and reports success."""
    # the field NAME is toml-derived free text -> a repr() literal only (see render_revert_campaign)
    head = ['"""Revert an `ff9mapkit deploy` single-field install."""',
            "import shutil", "from pathlib import Path",
            f"FIELD = {str(name)!r}",
            f"STAMP = {str(stamp)!r}",
            f"live = Path(r{str(live_root)!r})"]
    if snap is None:
        return "\n".join(head + [
            "if live.is_dir():",
            "    shutil.rmtree(live, ignore_errors=True)",
            "    print('removed', live, '(this deploy created it)')",
            "else:",
            "    print('nothing to remove --', live, 'is already gone')",
            "print('RELAUNCH the game: it reads its mod folders only when it starts.')",
            "print('reverted field deploy', FIELD, STAMP)", ""])
    return "\n".join(head + [
        f"snap = Path(r{str(snap)!r})",
        "if snap.is_dir():",
        "    shutil.rmtree(live, ignore_errors=True)",
        "    shutil.copytree(snap, live)",
        "    print('restored', live)",
        "else:",
        "    print('WARNING: snapshot missing -- left', live, 'untouched:', snap)",
        f"print('reverted field deploy {stamp}')", ""])


def deploy_field(target, *, game=None, mod_folder=None, apply=False, allow_name_collision=False,
                 allow_id_collision=False, allow_drop=False, out_dist=None, no_mod_list=False,
                 backups_dir, reverts_dir, verbose=True) -> dict:
    """Reversibly install ONE ``field.toml`` into ``<game>/<mod_folder>`` -- the single-field twin of
    :func:`deploy_campaign`. Its sibling is :func:`ff9mapkit.deployfield.deploy_field_at_id` (``deploy --id``),
    the per-id deploy into a SHARED folder that ``tools/deploy_field.py`` is a shim over.

    SAFE BY DEFAULT: with ``apply=False`` it lints, prints the plan, and touches nothing. With ``apply=True``
    it builds to a staging dir, runs the name/id/text-shadow guards, snapshots any existing folder to
    ``backups_dir``, installs wholesale, puts the folder into the game's mod list (:mod:`ff9mapkit.modlist`, unless
    ``no_mod_list``), and writes ``revert_field_<name>.py`` into ``reverts_dir``.

    ``mod_folder`` defaults to a DEDICATED folder (:func:`default_field_folder`). Pointed at a SHARED folder
    that holds other fields, the wholesale install would unregister them, so it ABORTS unless ``allow_drop``
    -- the same rule ``build_mod`` enforces for ``--out``; iterating into a shared folder is
    :func:`ff9mapkit.deployfield.deploy_field_at_id`'s job. Returns a report dict with ``rc`` (0 ok / 2 abort) + ``revert``.
    Raises :class:`DeployError` on a fatal misconfiguration."""
    out, err = _emit(verbose)
    from .build import BuildError, FieldProject, build_mod, lint_all
    from .journey import hub_of
    game = Path(game) if game is not None else find_game_path()
    backups_dir, reverts_dir = Path(backups_dir), Path(reverts_dir)
    target = Path(target)
    report: dict = {"ok": False, "rc": 2, "applied": False, "mod_folder": None, "field_id": None,
                    "field_name": None, "revert": None, "created_folder": None, "dist": None}
    try:
        proj = FieldProject.load(target)
    except (OSError, ValueError) as e:
        raise DeployError(f"failed to load {target}: {e}")
    hub = hub_of(target)
    if hub is not None:
        raise DeployError(_hub_has_a_folder(target, hub, game))

    folder = mod_folder or default_field_folder(proj.name)
    live_root = game / folder
    existed = live_root.is_dir()
    listed = modlist.plan(game, [folder], leave=no_mod_list)
    order = list(listed.after.names)
    report.update(mod_folder=folder, field_id=proj.id, field_name=proj.name)

    # --- lint (offline; aborts on structural errors, same gate as `ff9mapkit lint`) ---
    rep = lint_all(proj)
    for tag, items in rep.tagged:                  # every advisory slot -- this loop once dropped [schema]
        for w in items:
            out(f"  warn  [{tag}] {w}")
    if rep.errors:
        err(f"field lint FAILED ({len(rep.errors)} error(s)):")
        for e in rep.errors:
            err("  error:", e)
        return report

    # --- the plan (always printed) ---
    out(f"field '{proj.name}' (id {proj.id})  ->  mod folder '{folder}'  ({live_root})")
    out(f"  target folder: {'EXISTS -- snapshot, then wholesale replace' if existed else 'NEW -- created by this deploy'}")
    if mod_folder is None:
        out("  (dedicated folder, derived from the field name -- pass mod_folder to install elsewhere)")
    out(f"  text block: {proj.text_block}")
    out("  will contain: DictionaryPatch.txt (FieldScene line) + EVT_<name>.eb.bytes x7 langs + the scene "
        "dir, plus ForkDonorPatch/BattlePatch/TextPatch/start-state CSVs when the field uses them")
    same = DS.same_rooms(game, folder, {proj.id: ("FieldScene", proj.name, *proj.was)}, folder_names=order)
    cwarn = DS.name_collision_warning(
        DS.check_name_collisions(game, folder, {f"EVT_{proj.name}"}, set(), folder_names=order, same=same), folder)
    if cwarn:
        out("  !! " + cwarn.replace("\n", "\n     "))
    if same and not apply:
        out("  " + _say_same(same, folder).replace("\n", "\n  "))
    out("  name/id/text-shadow checks run against the BUILT dist at apply, so apply may catch what a clean "
        "dry-run did not.")

    if not apply:
        for line in modlist.told(listed, done=False):
            out(f"  {line}")
        out("\nDRY-RUN -- no game files touched. Re-run with --apply to install.")
        report.update(ok=True, rc=0)
        return report

    # ===================== apply: touch the game (reversibly) =====================
    stamp = _stamp()
    try:                                               # a room that borrows a picture can't be built without its camera
        for line in hubroom.provide(target, game=game, people=False):
            out(f"  {line}")
    except RuntimeError as e:
        raise DeployError(str(e))
    with tempfile.TemporaryDirectory(prefix="ff9deploy-") as _tmp:
        dist_root = Path(out_dist) if out_dist else Path(_tmp) / "dist"
        try:
            info = build_mod([proj], dist_root, mod_name=folder,
                             description=f"ff9mapkit field {proj.name} ({proj.id})")
        except BuildError as e:
            raise DeployError(f"build failed: {e}")
        for w in info.get("warnings", []) or []:
            out("  warn:", w)
        report["dist"] = str(dist_root)

        # --- guards vs the BUILT dist (EVT + FBG scene names, GLOBAL EventDB ids, text-block shadow) ---
        built = DS.rooms_at(dist_root)
        same = DS.same_rooms(game, folder, built, folder_names=order)
        if same:
            out("\n" + _say_same(same, folder))
        if DS.same_rooms_hide_us(same) and not allow_name_collision:
            err("\nABORTING before install (no game files touched): the game would not show this room. Pass "
                "allow_name_collision to install it anyway.")
            return report
        cwarn = DS.name_collision_warning(
            DS.check_name_collisions(game, folder, DS.eb_names_at(dist_root), DS.scene_names_at(dist_root),
                                     folder_names=order, same=same), folder)
        if cwarn:
            out("\n  !! " + cwarn)
            if not allow_name_collision:
                err("\nABORTING before install (no game files touched). Rename the field, or pass "
                    "allow_name_collision to install anyway.")
                return report
        iwarn = DS.id_collision_warning(
            DS.check_id_collisions(game, folder, built.keys(), folder_names=order, same=same), folder)
        if iwarn:
            out("\n  !! " + iwarn)
            if not allow_id_collision:
                err("\nABORTING before install (no game files touched). EventDB/SceneData are GLOBAL -- a "
                    "colliding id black-screens on a null .eb. Use an id no stacked folder registers, or "
                    "pass allow_id_collision to install anyway.")
                return report
        _dist_blocks = set().union(*(DS.blocks_at(dist_root, L) for L in LANGS))
        twarn = DS.text_shadow_warning(
            DS.check_text_block_shadows(game, folder, _dist_blocks, lang=None, folder_names=order,
                                        verbatim_blocks=DS.fork_donor_blocks_at(dist_root)), folder)
        for w in (twarn, DS.tile_size_warning(game, dist_root), *_song_and_model_warnings(game, folder, dist_root, order)):
            if w:
                out("\n  !! " + w)

        # --- the gate + snapshot + install run under the FOLDER lock (<game>/<folder>.ff9lock, OUTSIDE the
        #     folder -- the rmtree below can't delete it): a wholesale replace can't hold the per-file
        #     sidecar locks inside a tree it deletes, so without this a concurrent writer's LOCKED rewrite
        #     could land between snapshot and rmtree and be silently destroyed. A TIMEOUT aborts loudly.
        try:
            with fsutil.locked_mod_folder(live_root):
                # --- the SHARED-FOLDER gate. Installing wholesale into a folder that registers fields this build
                #     does not emit unregisters them: their .eb/.mes stay on disk, so nothing looks wrong until the
                #     engine black-screens on the field whose FieldScene line vanished. Same rule build_mod enforces
                #     for `--out`; the surgical per-id merge that makes this safe is deployfield (`deploy --id`).
                if existed:
                    _lost = _regs_wiped(ModLayout(live_root), dist_root)
                    if _lost:
                        out("\n  !! " + _wiped_regs_warning(_lost, dist_word="built field"))
                        if not allow_drop:
                            err(f"\nABORTING before install (no game files touched). '{folder}' holds other fields; a "
                                f"single-field install OWNS its folder and replaces it wholesale. Install into a "
                                f"dedicated folder (the default), or pass allow_drop to replace anyway.")
                            return report
                    if _quiet := _songs_wiped(live_root, dist_root):
                        out("\n  !! " + _quiet)

                # --- snapshot, install, revert ---
                snap = None
                if existed:
                    snap = backups_dir / f"{folder}.pre-{proj.name}.{stamp}"
                    snap.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(live_root, snap)
                    out(f"snapshot {live_root} -> {snap}")

                # Write the revert BEFORE the risky copytree -- a failure partway (disk full, locked file, AV) must
                # still leave a usable revert, not a naked snapshot the user has to restore by hand.
                reverts_dir.mkdir(parents=True, exist_ok=True)
                rev = reverts_dir / f"revert_field_{re.sub(r'[^A-Za-z0-9_-]', '', str(proj.name)) or 'field'}.py"
                rev.write_text(_render_field_revert(live_root, snap, stamp, proj.name),
                               encoding="utf-8", newline="\n")
                report["revert"] = rev
                report["created_folder"] = not existed

                try:
                    shutil.rmtree(live_root, ignore_errors=True)
                    shutil.copytree(dist_root, live_root)
                except OSError as e:
                    err(f"\nERROR installing -> {live_root}: {e}")
                    if snap is not None:
                        try:
                            shutil.rmtree(live_root, ignore_errors=True)
                            shutil.copytree(snap, live_root)
                            err(f"Restored the pre-install snapshot from {snap}.")
                        except OSError as e2:
                            err(f"Restoring the snapshot ALSO failed ({e2}) -- {live_root} may be half-installed. "
                                f"Restore by hand: copy {snap} -> {live_root}, or run: py {rev}")
                    return report
        except fsutil.FileLockTimeout as e:
            err(f"\nABORTING before install (no game files touched): {e}")
            err(f"Another session's deploy/revert holds the folder lock for '{folder}' -- re-run once it "
                f"finishes.")
            return report
    out(f"installed -> {live_root}  (field {proj.id} '{proj.name}')")
    report["applied"] = True
    listed, unlist = _switch_on(game, [folder], leave=no_mod_list, backups_dir=backups_dir, stamp=stamp, out=out)
    share_songs(game, [folder], listed, backups_dir=backups_dir, stamp=stamp, out=out)
    if unlist:
        rev.write_text(rev.read_text(encoding="utf-8") + unlist, encoding="utf-8", newline="\n")

    # --- the manual steps this function cannot perform ---
    _manual_steps(out, listed,
                  [f"RELAUNCH the game ONCE. It reads its mod list only when it starts, and a NEW field id ({proj.id})",
                   "only registers its FieldScene line on a fresh launch -- the ~ menu's Reload alone will not",
                   "register it. Later content edits to this field DO hot-reload."],
                  f"Reach it in game: ~ -> Warp to field -> {proj.id}.")
    out(f"Then PLAYTEST and report.   revert: py {rev}")
    report.update(ok=True, rc=0)
    return report


# --------------------------------------------------------------------------- journey deploy
def _stamp() -> str:
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def _game_or_none():
    """``find_game_path`` RAISES when no install resolves; the dry-run / offline path wants a soft None."""
    try:
        return find_game_path()
    except Exception:
        return None


def _render_link_revert(results, stamp) -> str:
    """A revert that restores every backed-up boundary .eb the link step patched."""
    pairs = [(live, bkp) for r in results for live, bkp in r.get("backups", [])]
    lines = [f'"""Revert journey link rewrites ({stamp}): restore the boundary .eb backups."""',
             "import shutil", "from pathlib import Path", "PAIRS = ["]
    lines += [f"    ({live!r}, {bkp!r})," for live, bkp in pairs]
    lines += ["]", "for live, bkp in PAIRS:",
              "    if Path(bkp).is_file(): shutil.copyfile(bkp, live); print('restored', live)",
              "    else: print('WARNING: backup missing --', bkp)",
              f"print('reverted journey links {stamp}')", ""]
    return "\n".join(lines)


def _render_unified_revert(captured, stamp) -> str:
    """ONE revert that runs each captured per-step revert in REVERSE deploy order (undo New Game -> hub ->
    links -> campaigns). Each child revert is a complete, self-contained script run via runpy."""
    lines = [f'"""Revert journey deploy ({stamp}): run each step\'s revert in reverse order."""',
             "import runpy", "from pathlib import Path", "REVERTS = ["]
    lines += [f"    r{p!r}," for p in reversed(captured) if p]
    lines += ["]", "for _r in REVERTS:",
              "    _p = Path(_r)",
              "    if _p.is_file():",
              "        print('--- reverting', _p.name)",
              "        runpy.run_path(str(_p), run_name='__main__')",
              "    else:",
              "        print('WARNING: revert missing --', _p)",
              f"print('reverted journey deploy {stamp}')", ""]
    return "\n".join(lines)


class _Undo:
    """The undo of a journey's deploy, step by step. The scripts of one hub lie in a folder of their own (``at``), or the deploy
    of another hub would write over them. ``revert_journey.py`` beside that folder undoes the LAST deploy of any."""

    def __init__(self, reverts_dir, hub_id, stamp):
        self.at, self.stamp, self.steps = Path(reverts_dir) / f"journey-{hub_id}", stamp, []
        self.at.mkdir(parents=True, exist_ok=True)
        self.script = self.at / "revert_journey.py"

    def add(self, step) -> None:
        """One more step is done, and this script undoes it (None = there is nothing to undo). From now on the script on the
        disk undoes all of them so far."""
        if not step:
            return
        self.steps.append(step)
        text = _render_unified_revert(self.steps, self.stamp)
        for path in (self.script, self.at.parent / self.script.name):
            path.write_text(text, encoding="utf-8", newline="\n")


def _render_folder_revert(live_root, snap, stamp) -> str:
    """A revert that restores a wholesale/overlay folder install from its pre-install snapshot."""
    return "\n".join([
        f'"""Revert journey folder install ({stamp}): restore {Path(live_root).name}."""',
        "import shutil", "from pathlib import Path",
        f"live = Path(r{str(live_root)!r})", f"snap = Path(r{str(snap)!r})",
        "if snap.is_dir():",
        "    shutil.rmtree(live, ignore_errors=True)",
        "    shutil.copytree(snap, live)",
        "    print('restored', live)",
        "else:",
        "    print('WARNING: snapshot missing -- left', live, 'untouched:', snap)",
        f"print('reverted folder install {stamp}')", ""])


def _capture_path(src, reverts_dir, dst_name):
    """Copy a step's returned revert script to a per-step name (so the next step's same-named revert can't
    overwrite it). Returns the captured path str, or None if the source wasn't written."""
    if not src:
        return None
    src = Path(src)
    if not src.is_file():
        return None
    reverts_dir = Path(reverts_dir)
    reverts_dir.mkdir(parents=True, exist_ok=True)
    dst = reverts_dir / dst_name
    shutil.copyfile(src, dst)
    return str(dst)


def _switch_on(game, folders, *, top=False, leave, backups_dir, stamp, out) -> tuple:
    """Put the ``folders`` of a finished install into the game's mod list, and say so. Returns the change, and the lines for
    the deploy's undo script that take it back (``""`` when the list stayed as it was)."""
    listed = modlist.switch_on(game, folders, top=top, leave=leave, backups_dir=backups_dir, stamp=stamp)
    for line in modlist.told(listed):
        out(line)
    return listed, modlist.undo_code(modlist.record(listed, game), game, backups_dir)


def _manual_steps(out, listed, *steps) -> None:
    """What is left to do after a deploy, numbered: the mod list, if ``listed`` says that it could not be changed, and then
    ``steps``, each a line or several."""
    out("\n=== MANUAL STEPS (this deploy cannot do these) ===")
    for n, step in enumerate(filter(None, [listed and modlist.by_hand(listed), *steps]), 1):
        first, *more = [step] if isinstance(step, str) else step
        out(f"{n}. {first}")
        for line in more:
            out(f"   {line}")


def _run_links(plan, game, stamp, *, backups_dir, reverts_dir, mod_folder_override=None, out=print):
    """Apply the cross-campaign link .eb rewrites. Returns ``(revert_path_or_None, all_wirable_links_found)``."""
    from . import journey as J
    wirable = [lk for lk in plan.links if lk.retargetable]
    if not wirable:
        out("  (no auto-wirable cross-campaign links -- overworld-only/ambiguous; see the playbook notes)" if plan.links
            else "  (nothing to rewire: no forked room here has an exit into another campaign)")
        return None, True
    bdir = Path(backups_dir) / f"journey-links.{stamp}"
    results = J.apply_link_rewrites(plan, game, dry_run=False, backup_dir=bdir,
                                    mod_folder_override=mod_folder_override)
    ok = True
    for r in results:
        if r["found"] and r["mode"] == "worldmap_inject":
            out(f"  linked {r['eb']}: overworld exit -> Field({r['dst_id']}) region  "
                f"({r['regions']} region(s), {r['langs']} lang file(s))")
        elif r["found"]:
            out(f"  linked {r['eb']}: {r['remap']}  ({r['langs']} lang file(s))")
        elif r["mode"] == "worldmap_inject":
            ok = False
            out(f"  !! {r['eb']}: no tag-2 WorldMap walk-out region in the deployed .eb -- boundary a VERBATIM fork?")
        else:
            ok = False
            out(f"  !! {r['eb']}: no Field({list(r['remap'])[0] if r['remap'] else '?'}) in the deployed "
                f".eb -- boundary a VERBATIM fork?")
    if not any(r["found"] for r in results):
        return None, ok
    reverts_dir = Path(reverts_dir)
    reverts_dir.mkdir(parents=True, exist_ok=True)
    rev = reverts_dir / "revert_journey_links.py"
    rev.write_text(_render_link_revert(results, stamp), encoding="utf-8", newline="\n")
    return str(rev), ok


def _newgame_landing(plan, newgame) -> "tuple[int | None, str, str | None]":
    """``(field id, what it is, why not)`` for ``newgame`` = none | hub | entry. Asked BEFORE a file is touched: a
    choice the manifest cannot serve was refused in the last step, with every folder already installed."""
    if newgame == "hub":
        return plan.hub_field_id, "the hub", None
    if newgame == "entry":
        if plan.entry_field_id is None:
            return None, "", ("newgame='entry' starts New Game in the first room of THE journey, and this file has "
                              "more than one (or none) -- use newgame='hub' and let the player pick")
        return plan.entry_field_id, "the opening, no menu", None
    return None, "", None


def _start_skipped(plan, newgame) -> "str | None":
    """What to say when New Game goes straight into a room this deploy does not build: nothing sets the starting
    state there. (A campaign's own first room is built to set it: ``build_deploy_plan(newgame="entry")``.)"""
    if newgame != "entry" or not plan.starts or any(s.start is not None for s in plan.campaign_steps):
        return None
    return (f"New Game goes straight into field {plan.entry_field_id}, which this deploy does not build, so nothing "
            f"sets the journey's starting state ({next(iter(plan.starts.values()))}). Use --newgame hub, or put it in "
            f"that room's own [startup] / [party].")


def _say_start(plan, newgame, out) -> None:
    """Under the manual steps: where the starting state comes from, for whoever tests with a warp."""
    if plan.starts and newgame != "entry":
        out("   (The hub's menu sets a journey's starting state as you pick it: warping straight to a first room "
            "skips it.)")


def _in_a_whole_hub(game, plan, mod_folder, same) -> str:
    """Why a campaign is not deployed by itself: a hub's deploy has put all of its stories into one folder. That one is the
    folder that this would replace whole, or it stands above it. ``""`` = there is none."""
    from .journey import rows_beside
    merged = next((f for f in [mod_folder, *(s.other_folder for s in same if s.relation == "shadows_us")]
                   if (Path(game) / f / _JOURNEY_MARKER).is_file()), None)
    if merged is None:
        return ""
    own = merged.lower() == mod_folder.lower()
    beside = rows_beside(plan.root, {m.new_id for m in plan.members}) if plan.root is not None else None
    file = beside[0] if beside else "<its journeys.toml>"
    return (f"{merged} has a hub and all of its stories in it, "
            + ("and this would replace them with this one campaign." if own else "and the game goes on showing the copy there.")
            + f" Deploy the hub: ff9mapkit deploy-journey {file} --apply. For a change to one room, deploy only that room.")


def _say_same(same, folder) -> str:
    """:func:`deploystack.same_rooms_note` as the deploys print it: a remark, or in front of a refusal the reason for it."""
    lines = DS.same_rooms_note(same, folder).splitlines()
    return "\n".join(("!! " if s.relation == "shadows_us" else "note: ") + line for s, line in zip(same, lines))


def _single_folder_name(manifest, single_folder) -> str:
    """The one merged ``FF9CustomMap-*`` folder name: an explicit ``single_folder`` if non-empty, else derived
    from the hub name (distinct from any campaign's own folder)."""
    from . import hub as _hub
    if isinstance(single_folder, str) and single_folder:
        nm = single_folder
        return nm if nm.startswith("FF9CustomMap") else f"FF9CustomMap-{nm}"
    token = _hub.name_token(manifest.hub.get("name", "journey")).lower() if manifest.hub else "journey"
    return f"FF9CustomMap-{token}"


def one_folder_of(manifest) -> str:
    """The mod folder that a deploy puts the hub and all its stories into."""
    return _single_folder_name(manifest, "")


def hub_in_game(game, manifest) -> "str | None":
    """The mod folder in which the game has the hub of a ``journeys.toml``, the highest if there are two: one of its own,
    or the one that the whole journey was merged into. None = it is not installed."""
    from .deployfield import sandbox_name
    from .journey import home_of, hub_folder
    fid = manifest.hub.get("id")
    if fid is None:
        return None
    named = {("FieldScene", name) for name in (str(manifest.hub.get("name")), sandbox_name(fid))}
    own = hub_folder(manifest, {plan.mod_folder for plan, _dir in home_of(manifest).plans.values()})
    return next((f for f in dict.fromkeys([*folder_order(game), own])
                 if DS.dictionary_ids_at(Path(game) / f).get(fid) in named), None)


def newgame_past_the_hub(game, place, room_id) -> bool:
    """Whether New Game goes straight into this room, the first of its story (``place``: :class:`ff9mapkit.home.Place`),
    with the hub installed too. A journey deployed with ``--newgame entry`` builds the room so that the story counts as
    picked there; without that nothing offers the way home, and the hub has no *Continue* for it."""
    if place is None or not place.first or place.hub is None:
        return False
    entry = newgame.live_entry(game)
    return (entry is not None and entry[1] == int(room_id)
            and any(place.hub in DS.dictionary_ids_at(Path(game) / f) for f in folder_order(game)))


def _with_its_stories(manifest) -> str:
    return f"Deploy the hub with its stories: ff9mapkit deploy-journey {manifest.path} --apply"


def stories_renumbered(stories, journeys, wrong) -> str:
    """Why a room is not deployed without the rest where the game has ``stories`` under other numbers in a save than the
    file ``journeys`` gives them, and the two ways on. ``wrong`` = what the room would do."""
    return (f"the game's copy of {stories} is from before {journeys.name} gave its stories these numbers, so {wrong}. To write "
            f"the game's numbers into the file: ff9mapkit write-numbers {journeys} --from game --apply. To go on with the new "
            f"ones, deploy the hub with its stories: ff9mapkit deploy-journey {journeys} --apply --reflow-flags")


def _hub_has_a_folder(toml, manifest, game) -> str:
    """Why :func:`deploy_field` leaves the hub's room alone. The folder that it would give the room is another one than the
    game has the hub in; or it is that one (Windows does not mind upper and lower case), and what a journey's deploy put
    there beside the room goes with it: the New Game entry."""
    fid, name, at = manifest.hub["id"], manifest.hub["name"], hub_in_game(game, manifest)
    if at is None:
        return f"{name} is the hub of {manifest.path.name}: its menu leads to other rooms. {_with_its_stories(manifest)}"
    return (f"{name} is the hub of {manifest.path.name}, and the game has it in {at}, a folder with more than this room in it. "
            f"To renew only the room: ff9mapkit deploy {toml} --id {fid} --name {name} --mod-folder {at} --apply")


class HubAlone(NamedTuple):
    """What a deploy of the hub's room by itself runs into (:func:`hub_room_alone`)."""
    stop: str = ""                   # why it must not be deployed so
    said: tuple = ()                 # what to say about it
    other: str = ""                  # another mod folder that already has this hub


def hub_room_alone(toml, field_id, mod_folder, game=None) -> HubAlone:
    """What the game has to have before the room ``toml`` is deployed without its stories, if it is the hub of a
    ``journeys.toml``, or a room of the campaign that is: its menu leads to rooms that other deploys install, and it finds the
    player's place in a story by the story's number in a save. Nothing for any other room, or without an install to ask: the
    deploy says that itself."""
    from .hometoml import offers_stories
    from .journey import hub_of, hub_with, member_of
    first = manifest = hub_of(toml)
    if manifest is None and (room := member_of(toml)) is not None:
        manifest = hub_with(room.plan.root)
    if manifest is None:
        return HubAlone()
    try:
        game = find_game_path(game)
    except ConfigError:
        return HubAlone()
    alone = _hub_without_stories(manifest, game, menu=first is not None or offers_stories(C.load_room(Path(toml))))
    at = hub_in_game(game, manifest)
    other = at if not alone.stop and at not in (None, str(mod_folder)) and int(field_id) == manifest.hub["id"] else ""
    if not other:
        return alone
    return HubAlone(said=(f"the game has this hub in {at}, and this puts a second one into {mod_folder}: only one of them "
                          f"shows. Deploy it where it is: --mod-folder {at}", *alone.said), other=other)


def _hub_without_stories(manifest, game, *, menu) -> HubAlone:
    """The same for all of the hub, whether it is one room or a campaign: ``stop`` and what to say of the stories themselves.
    ``menu`` = somebody in what is deployed offers them."""
    from .journey import home_of
    from .pack import CUSTOM_ID_MIN
    home, at, order = home_of(manifest), hub_in_game(game, manifest), folder_order(game)
    if at not in order:                              # Memoria.ini doesn't load it yet: look where the deploys put things
        order += [f for f in (at, *(plan.mod_folder for plan, _dir in home.plans.values())) if f]
    roots = [Path(game) / f for f in dict.fromkeys(order)]
    numbers = {m.get("id"): m.get("story") for r in reversed(roots) for m in _record.members(r)}
    again = _with_its_stories(manifest)
    moved = {s.name: n for s in home.stories for i, n in numbers.items() if s.has_room(i) and n != s.number}
    if any(n is not None for n in moved.values()):
        return HubAlone(stop=stories_renumbered(_named([*moved]), manifest.path,
                                                "this hub would look for the player's place in the wrong one"))
    if moved:
        return HubAlone(stop=f"the game's copy of {_named([*moved])} is from before it was a story of {manifest.path.name}, so "
                             f"its rooms keep no place that this hub could lead back to. {again}")
    said, there = [], set().union(*(DS.dictionary_ids_at(r) for r in roots))
    rows = [*((s.name, s.entry) for s in home.stories), *((row["text"], row["warp"]) for _id, row in home.others)] if menu else []
    absent = [name for name, entry in rows if entry >= CUSTOM_ID_MIN and entry not in there]
    if absent:
        said.append(f"{_named(absent)} {'are' if len(absent) > 1 else 'is'} not in the game yet: picking "
                    f"{'one of them' if len(absent) > 1 else 'it'} opens a black screen. {again}")
    return HubAlone(said=tuple(said))


def _install_hub(hub, hub_id, hub_folder, game, *, order, backups_dir, reverts_dir, stamp, out):
    """Build the hub (``hub`` = what :func:`ff9mapkit.journey.generate_hub` returned) and install it into its DEDICATED
    folder via a non-destructive OVERLAY (so a prior New-Game override in that folder survives -- matching
    deploy_field's per-id merge spirit), snapshotting first. Only what a one-folder deploy
    (:func:`_apply_journey_single`) left there goes first: this folder stands above those of the campaigns, so the rooms
    in it would hide the ones just installed. ``order`` = the mod list as the deploy will leave it. Returns the per-step
    revert path."""
    import tempfile

    from . import build as B
    from . import journey as J
    live_root = Path(game) / hub_folder
    tmp = Path(tempfile.mkdtemp(prefix="ff9-hub-"))
    dist = tmp / "mod"
    B.build_mod([J.hub_project(hub)], dist, mod_name=hub_folder)
    # the hub ships a text block of its own and had NO collision check at all -- and it usually installs to a
    # HIGH-priority folder, so a squat here shadows every lower folder as well as the vanilla location.
    try:
        _tw = DS.text_shadow_warning(
            DS.check_text_block_shadows(game, hub_folder,
                                        set().union(*(DS.blocks_at(dist, L) for L in LANGS)),
                                        lang=None, folder_names=order,
                                        verbatim_blocks=DS.fork_donor_blocks_at(dist)), hub_folder)
        if _tw:
            out("\n  !! " + _tw)
    except Exception:                                       # noqa: BLE001 -- a guard must never block a deploy
        pass
    snap = Path(backups_dir) / f"{hub_folder}.pre-hub-{hub_id}.{stamp}"
    snap.parent.mkdir(parents=True, exist_ok=True)
    # FOLDER lock around snapshot -> overlay: the overlay's copytree replaces files a concurrent field
    # deploy may be mid-rewrite on, and the snapshot must capture the state the install actually replaces.
    # A FileLockTimeout PROPAGATES to the caller's except -> a loud journey abort.
    with fsutil.locked_mod_folder(live_root):
        live_root.mkdir(parents=True, exist_ok=True)
        if snap.exists():
            shutil.rmtree(snap, ignore_errors=True)
        shutil.copytree(live_root, snap)
        merged = (live_root / _JOURNEY_MARKER).is_file()
        if merged:
            new_game = _new_game_entry(live_root)
            shutil.rmtree(live_root)
        shutil.copytree(dist, live_root, dirs_exist_ok=True)    # overlay -- preserves a prior New-Game override
        if merged:
            _keep_new_game(game, hub_folder, new_game, out)
            out(f"  '{hub_folder}' had the whole journey in it from a one-folder deploy. It has only the hub now.")
    out(f"installed hub field {hub_id} -> {live_root}  (snapshot {snap.name})")
    reverts_dir = Path(reverts_dir)
    reverts_dir.mkdir(parents=True, exist_ok=True)
    rev = reverts_dir / f"revert_journey_hub_{hub_id}.py"
    rev.write_text(_render_folder_revert(live_root, snap, stamp), encoding="utf-8", newline="\n")
    return str(rev)


def _town_is_ready(manifest, game, out, err) -> bool:
    """Get what the rooms of a hub that is a campaign still lack from the game (:func:`ff9mapkit.hubroom.provide`), as for a
    hub that is one room: before the campaigns are built, for this one is among them. False = it can't be a hub."""
    from . import journey as J
    try:
        said = J.generate_hub(manifest.path, extract_camera=True, game=game)["said"]
        plan = C.load_campaign(manifest.root / manifest.hub_campaign / "campaign.toml")
        for m in plan.members:
            said += hubroom.provide(plan.root / m.toml_rel, game=game, people=False)
        for line in said:
            out(f"  {line}")
    except Exception as e:                                # noqa: BLE001 -- said in full, and nothing was touched
        err(f"\nABORT (no game files touched): the hub does not build -- {e}")
        return False
    return True


def _flags_from(step) -> str:
    """Where a campaign's story flags come from, for the line that says that it is being built."""
    return "story flags as its rows say" if step.flag_base is None else f"flag_base {step.flag_base}"


def _pass_on(err, what, warnings, *, shown: int = 20) -> None:
    """What a build says without refusing: somebody stands off the floor, a door leads nowhere. A journey deploy builds
    for the author, so nobody else tells them."""
    for w in warnings[:shown]:
        err(f"  warning: {what}: {w}")
    if len(warnings) > shown:
        err(f"  ... and {len(warnings) - shown} more warnings about {what}")


def _apply_journey(manifest, plan, *, game, newgame, hub_out, backups_dir, reverts_dir, out, err,
                   allow_reflow=False, no_mod_list=False):
    """The ONE-SHOT in-game deploy: each campaign -> links -> hub -> the game's mod list -> New Game, with ONE unified
    revert. Returns ``(rc, unified_revert_path_or_None)``."""
    import tempfile

    from . import build as B
    from . import campaign as C
    from . import journey as J
    from . import newgame as _ng
    if plan.folder_conflicts:
        err("ABORT (no game files touched): campaigns have the same mod_folder, and a deploy replaces a campaign's whole "
            "folder:")
        for mf, a, b in plan.folder_conflicts:
            err(f"  {a!r} and {b!r} both -> {mf!r}")
        err("Give each its own mod_folder in its campaign.toml, or deploy everything into one folder: --single-folder, in "
            "the Workspace *Single mod folder*.")
        return 2, None
    if game is None:
        err("no FF9 install found -- can't deploy.")
        return 2, None
    if plan.hub_field_id is None:
        err("ABORT: the manifest has no [hub] id to deploy New Game into.")
        return 2, None
    target, what, problem = _newgame_landing(plan, newgame)
    if problem:
        err(f"ABORT (no game files touched): {problem}.")
        return 2, None

    hub_name = manifest.hub.get("name") if manifest.hub else None
    folders = plan.folders
    order = list(modlist.plan(game, folders, top=True, leave=no_mod_list).after.names)
    col = J.preflight_collisions(plan, game, hub_name=hub_name, order=order)
    if col.has_blockers:
        err("\n" + J.render_collision_report(col))
        return 2, None

    stamp = _stamp()
    if not plan.hub_folder:
        # build_deploy_plan derives a DEDICATED hub folder whenever [hub] id is set (checked just above),
        # so this is unreachable today -- but the old fallback here was `or resolve_highest_folder(...)`,
        # which would OVERLAY the hub onto the highest-priority SHARED folder and let copytree replace
        # that folder's DictionaryPatch.txt with the hub's single line: every field registered there
        # unregistered in one step. Fail loud; never fall back to a shared folder.
        err("ABORT: the journey plan carries no dedicated hub folder (plan.hub_folder is None).")
        return 2, None
    hub_folder = plan.hub_folder
    undo = _Undo(reverts_dir, plan.hub_field_id, stamp)
    reverts_dir = undo.at

    def _abort(msg):
        err(f"\nABORT mid-deploy: {msg}")
        if not undo.steps:                                # the undo of the deploy before this one stays
            return 2, None
        err(f"Partial state is reversible: py {undo.script}")
        return 2, str(undo.script)

    # (0) PRE-FLIGHT (NO game files touched): build every campaign + emit/build the hub, all offline.
    hub_toml = Path(hub_out) if hub_out else (manifest.path.parent / "hub.field.toml")
    out("\n=== 0. pre-flight: build every campaign + the hub offline (no game files touched) ===")
    if plan.town and not _town_is_ready(manifest, game, out, err):
        return 2, None
    built: dict = {}
    for s in plan.campaign_steps:
        dist = s.campaign_path.parent / "dist"
        seednote = f" + New Game files {s.seed_blocks}" if s.seed_blocks else ""
        out(f"  building {s.folder} ({_flags_from(s)}{seednote}) -> {dist}")
        try:
            done = C.build_campaign(s.campaign_path, out=dist, flag_base=s.flag_base, seed_blocks=s.seed_blocks,
                                    journey_start=s.start, own_text_blocks=True, joined=s.joined,
                                    adopt=s.adopt, allow_reflow=allow_reflow, game=game)
        except Exception as e:                            # noqa: BLE001
            err(f"\nABORT (no game files touched): campaign {s.folder} does not build -- {e}")
            return 2, None
        _pass_on(err, f"campaign {s.folder}", done["warnings"])
        built[s.folder] = dist
    info = {"said": [], "path": manifest.hub_room}        # (a hub that is a campaign is among the ones above)
    try:
        if not plan.town:
            info = J.generate_hub(manifest.path, out_path=hub_toml, extract_camera=True, game=game)
            with tempfile.TemporaryDirectory() as td:
                done = B.build_mod([J.hub_project(info)], Path(td) / "mod", mod_name="preflight")
    except Exception as e:                                # noqa: BLE001
        err(f"\nABORT (no game files touched): the hub does not build -- {e}")
        if manifest.hub_room is None and any(k in str(e).lower() for k in ("borrow", "camera", "scene", ".bgx")):
            err("  Provision the hub camera: set [hub] borrow_field = <real field id> (auto-extracted via "
                "UnityPy), or place the [hub] camera .bgx beside the journeys.toml.")
        return 2, None
    for line in info["said"]:
        out(f"  {line}")
    if plan.town:
        out(f"  all {len(built)} campaign(s) build OK, the hub among them ({plan.town.folder})")
    else:
        _pass_on(err, "the hub", done["warnings"])
        out(f"  all {len(built)} campaign(s) + the hub build OK -> {info['path']}"
            + (f"  (camera: {info['spec'].camera})" if manifest.hub_room is None else ""))

    col = J.preflight_collisions(plan, game, dists=built, hub_name=hub_name, order=order)
    if col.has_blockers:
        err("\n" + J.render_collision_report(col))
        return 2, None
    stale_note = J.render_collision_report(col)
    if stale_note:
        out("\n" + stale_note)

    # (1) INSTALL each prebuilt campaign dist -> its own stacked folder (no_warp; the hub owns New Game).
    out("\n=== 1. install campaigns ===")
    for s in plan.campaign_steps:
        # allow_link_wipe: the folder still carries the LAST deploy's door links, and step (2) writes them again.
        # allow_*_collision: the pre-flight has judged every folder but the journey's own, and those are all replaced
        # here, one after the other. A room that the last deploy had in another of them must not stop this one half way.
        rep = deploy_campaign(built[s.folder], game=game, mod_folder=s.mod_folder, apply=True, no_warp=True,
                              allow_name_collision=True, allow_id_collision=True, allow_link_wipe=True, joined=s.joined,
                              journey_step=order, backups_dir=backups_dir, reverts_dir=reverts_dir, verbose=(out is print))
        if rep["rc"] != 0:
            return _abort(f"campaign install for {s.folder} failed (rc {rep['rc']})")
        undo.add(_capture_path(rep["revert"], reverts_dir, f"revert_journey_campaign_{s.folder}.py"))

    # (2) cross-campaign links (LAST relative to campaign deploys -- the wholesale-replace gotcha)
    out("\n=== 2. links ===")
    link_rev, links_ok = _run_links(plan, game, stamp, backups_dir=backups_dir, reverts_dir=reverts_dir, out=out)
    undo.add(link_rev)
    if not links_ok:
        return _abort("a cross-campaign link did not apply (see !! above)")

    # (3) deploy the hub field into its DEDICATED folder
    out(f"\n=== 3. hub (folder {hub_folder}) ===")
    if plan.town:
        out(f"installed with the campaigns: the hub is {plan.town.folder}")
    else:
        try:
            hub_rev = _install_hub(info, plan.hub_field_id, hub_folder, game, order=order,
                                   backups_dir=backups_dir, reverts_dir=reverts_dir, stamp=stamp, out=out)
        except Exception as e:                            # noqa: BLE001
            return _abort(f"hub install (id {plan.hub_field_id}) failed -- {e}")
        undo.add(hub_rev)

    # (4) the game's mod list: the hub above its campaigns
    out("\n=== 4. the game's mod list ===")
    listed, unlist = _switch_on(game, folders, top=True, leave=no_mod_list, backups_dir=backups_dir, stamp=stamp, out=out)
    if unlist:
        undo.add(_unlist_script(unlist, reverts_dir))
    share_songs(game, folders, listed, backups_dir=backups_dir, stamp=stamp, out=out)
    for f in folders:                                     # (only now is every folder of the journey as it stays)
        for w in _song_and_model_warnings(game, f, Path(game) / f, order):
            out("\n  !! " + w)

    # (5) OPTIONALLY point New Game at this journey -- into the SAME dedicated hub folder. SINGLE-OWNER, opt-in.
    if target is not None:
        out(f"\n=== 5. New Game -> {what} (field {target}, folder {hub_folder}) ===")
        res = _ng.wire_from_stock(game, target, mod_folder=hub_folder,
                                  also=[hub_folder, *(s.mod_folder for s in plan.campaign_steps)],
                                  backups_dir=backups_dir, reverts_dir=reverts_dir, verbose=(out is print))
        if not res["ok"]:
            return _abort("New-Game wiring (wire_from_stock) failed"
                          + (f": {res['error']}" if res.get("error") else ""))
        undo.add(_capture_path(res["revert"], reverts_dir, "revert_journey_newgame.py"))
    else:
        out("\n=== 5. New Game: SKIPPED (New Game UNCHANGED; newgame='hub'|'entry' to opt in) ===")

    if newgame == "hub":
        reach = f"New Game now lands on the hub (field {plan.hub_field_id}); pick a journey, PLAYTEST."
    elif newgame == "entry":
        reach = (f"New Game now lands STRAIGHT in the opening (field {plan.entry_field_id}) -- no menu; "
                 f"PLAYTEST. (The hub still exists; reach it via ~ -> Warp {plan.hub_field_id}.)")
    else:
        reach = f"Reach the hub via ~ -> Warp {plan.hub_field_id} (New Game is UNCHANGED). Pick a journey, PLAYTEST."
    _manual_steps(out, listed, _RELAUNCH, reach, *_still_on(manifest, game, folders, order))
    _say_start(plan, newgame, out)
    out(f"Revert EVERYTHING (reverse order): py {undo.script}")
    return 0, str(undo.script)


#: The step after every journey deploy.
_RELAUNCH = "RELAUNCH once -- the game reads its mod list, and the numbers of new rooms and battles, only when it starts."


def _still_on(manifest, game, ours, order) -> list:
    """A step for each mod folder that the game loads and does not need any more: it has nothing but a story which was taken out
    of the hub, or nothing but what is in ``ours`` now. This deploy installs those and leaves every other folder as it is.
    ``order`` = the mod list as the deploy leaves it."""
    from . import journey as J
    on, left = {f.lower() for f in order} - {f.lower() for f in ours}, {}
    here = {i for f in ours for i in DS.dictionary_ids_at(Path(game) / f)}
    for j in manifest.rows:
        gone = any(j is one for one in manifest.removed)
        for p in J._readable_plans(manifest, [j]).values():
            has = set(DS.dictionary_ids_at(Path(game) / p.mod_folder)) if p.mod_folder.lower() in on else set()
            if has and has <= ({m.new_id for m in p.rows} if gone else here):
                left[p.mod_folder] = (f"It has {j.name}, which was taken out of the hub, and this deploy leaves that folder as it "
                                      f"is." if gone else f"All that it has is in {ours[0]} now.")
    return [f"Untick {folder} in the launcher (MODS > Installed Mods). {why}" for folder, why in left.items()]


def _unlist_script(code, reverts_dir) -> str:
    """The step of a journey's undo that takes its folders out of the game's mod list again."""
    rev = Path(reverts_dir) / "revert_journey_mod_list.py"
    rev.write_text(f'"""Undo what a journey deploy did to the game\'s mod list."""{code}', encoding="utf-8", newline="\n")
    return str(rev)


_JOURNEY_MARKER = JOURNEY_NAME      # written into a single-folder deploy so a re-deploy knows the folder is its own


def _step_numbers(step) -> dict:
    """What a save will know the rooms of one campaign of a journey by (:func:`ff9mapkit.campaign.numbers`)."""
    folder = step.campaign_path.parent
    return C.numbers(C.load_campaign(step.campaign_path), folder, joined=step.joined, flag_base=step.flag_base,
                     own_text_blocks=True)


def _journey_signature(manifest) -> str:
    """A stable id for a manifest's journey set, written into a single-folder deploy as ``.ff9journey``. A later
    re-deploy of the SAME journey reads it back to recognize its OWN folder -- even when a re-fork changed campaign
    ids (so the old ids would otherwise read as a 'foreign mod' to the wholesale-replace guard). A row that was taken
    out counts too: it may be the only one that the last deploy had."""
    ids = sorted(j.id for j in manifest.rows)
    return ",".join(ids) if ids else "(bare)"


def _folder_is_ours(live_root, manifest) -> bool:
    """True if ``live_root`` carries a ``.ff9journey`` marker matching this manifest -- i.e. it's THIS journey's
    prior single-folder deploy (safe to wholesale-replace), not an unrelated mod that happens to share the name. One
    journey in common is a match: a story may have been added to the file since, or taken out of it."""
    marker = Path(live_root) / _JOURNEY_MARKER
    try:
        there = marker.read_text(encoding="utf-8").strip() if marker.is_file() else None
    except OSError:
        there = None
    return there is not None and not set(there.split(",")).isdisjoint(_journey_signature(manifest).split(","))


def _apply_journey_single(manifest, plan, *, game, newgame, single_folder, allow_collision, hub_out,
                          backups_dir, reverts_dir, out, err, allow_reflow=False, no_mod_list=False):
    """ONE-SHOT single-folder deploy: build every campaign + the hub offline, MERGE them into ONE mod folder,
    install it (snapshot + wholesale-replace), apply the links IN that folder, put it at the top of the game's mod list,
    optionally wire New Game. Returns ``(rc, unified_revert_path_or_None)``."""
    import tempfile

    from . import build as B
    from . import campaign as C
    from . import deploystack as DS
    from . import journey as J
    from . import newgame as _ng
    if game is None:
        err("no FF9 install found -- can't deploy.")
        return 2, None
    if plan.hub_field_id is None:
        err("ABORT: the manifest has no [hub] id to deploy New Game into.")
        return 2, None
    target, what, problem = _newgame_landing(plan, newgame)
    if problem:
        err(f"ABORT (no game files touched): {problem}.")
        return 2, None
    folder = _single_folder_name(manifest, single_folder)
    stamp = _stamp()
    live_root = Path(game) / folder
    undo = _Undo(reverts_dir, plan.hub_field_id, stamp)
    reverts_dir = undo.at

    def _abort(msg):
        err(f"\nABORT mid-deploy: {msg}")
        if not undo.steps:                                # the undo of the deploy before this one stays
            return 2, None
        err(f"Partial state is reversible: py {undo.script}")
        return 2, str(undo.script)

    # (0) PRE-FLIGHT: build every campaign + the hub to its own dist, all OFFLINE.
    out("\n=== 0. pre-flight: build every campaign + the hub offline (no game files touched) ===")
    hub_toml = Path(hub_out) if hub_out else (manifest.path.parent / "hub.field.toml")
    if plan.town and not _town_is_ready(manifest, game, out, err):
        return 2, None
    built: dict = {}
    for s in plan.campaign_steps:
        dist = s.campaign_path.parent / "dist"
        out(f"  building {s.folder} ({_flags_from(s)}) -> {dist}")
        try:
            done = C.build_campaign(s.campaign_path, out=dist, flag_base=s.flag_base, seed_blocks=s.seed_blocks,
                                    journey_start=s.start, own_text_blocks=True, joined=s.joined,
                                    adopt=s.adopt, allow_reflow=allow_reflow, game=game)
        except Exception as e:                            # noqa: BLE001
            err(f"\nABORT (no game files touched): campaign {s.folder} does not build -- {e}")
            return 2, None
        _pass_on(err, f"campaign {s.folder}", done["warnings"])
        built[s.folder] = dist
    tmp = Path(tempfile.mkdtemp(prefix="ff9-journey-merge-"))
    hub_dist = built[plan.town.folder] if plan.town else tmp / "hub_dist"
    try:
        if not plan.town:
            info = J.generate_hub(manifest.path, out_path=hub_toml, extract_camera=True, game=game)
            done = B.build_mod([J.hub_project(info)], hub_dist, mod_name="hub")
            for line in info["said"]:
                out(f"  {line}")
            _pass_on(err, "the hub", done["warnings"])
    except Exception as e:                                # noqa: BLE001
        err(f"\nABORT (no game files touched): the hub does not build -- {e}")
        return 2, None
    out(f"  all {len(built)} campaign(s) build OK, the hub among them ({plan.town.folder})" if plan.town else
        f"  all {len(built)} campaign(s) + the hub build OK")

    # (1) MERGE every dist (+ the hub) into one merged dist, the campaign a journey starts in LAST: its New Game files
    #     win (the one that sets them, when journeys start in several).
    entry_step = next((s for s in plan.campaign_steps if s.seed_blocks), None) \
        or next((s for s in plan.campaign_steps if s.is_entry), None)
    entry_dist = built.get(entry_step.folder) if entry_step else None
    all_dists = [hub_dist] + [built[s.folder] for s in plan.campaign_steps if not s.is_hub]
    merged = tmp / "merged"
    try:
        info = J.merge_dists(all_dists, out=merged, folder_name=folder, entry_dist=entry_dist)
    except J.JourneyError as e:
        err(f"\nABORT (no game files touched): {e}")
        return 2, None
    for name, lost, won in info["replaced"]:
        out(f"  !! {name} is in both {lost} and {won}, and the two differ: the game gets {won}'s.")
    (merged / _JOURNEY_MARKER).write_text(_journey_signature(manifest), encoding="utf-8")   # so a re-deploy knows it's ours
    out(f"\n=== 1. merge -> one folder '{folder}' ({info['fields']} fields, {info['dists_merged']} dist(s)) ===")

    # (1.5) collision guards vs the FOREIGN FolderNames stack (the merged folder's own ids/names are fine).
    order = list(modlist.plan(game, [folder], top=True, leave=no_mod_list).after.names)
    registered = DS.rooms_at(merged)
    same = DS.same_rooms(game, folder, registered, folder_names=order)
    names = DS.check_name_collisions(game, folder, DS.eb_names_at(merged), DS.scene_names_at(merged),
                                     folder_names=order, same=same)
    ids = DS.check_id_collisions(game, folder, registered.keys(), folder_names=order, same=same)
    fix = J.other_numbers(plan, [c.field_id for c in ids], [c.name for c in names])
    # ... which is said below; the advice of these two is for a chain of forks and for a test slot
    nwarn, iwarn = (w and w.partition("\nFix: ")[0]
                    for w in (DS.name_collision_warning(names, folder), DS.id_collision_warning(ids, folder)))
    # the TEXT-BLOCK guard this path never ran: unlike _apply_journey (whose per-step deploy_campaign calls
    # carry it), the single-folder path builds campaigns directly and installs the merged dist itself.
    twarn = DS.text_shadow_warning(
        DS.check_text_block_shadows(game, folder, set().union(*(DS.blocks_at(merged, L) for L in LANGS)),
                                    lang=None, folder_names=order,
                                    verbatim_blocks=DS.fork_donor_blocks_at(merged)), folder)
    for w in (nwarn, iwarn, twarn, DS.tile_size_warning(game, merged),
              DS.other_battle_maps(game, folder, merged, order, same=same),
              *_song_and_model_warnings(game, folder, merged, order)):
        if w:
            out("\n  !! " + w)
    if (nwarn or iwarn) and not allow_collision:
        err("\nABORT before install (no game files touched): another mod folder has something else on these ids or "
            f"names. {fix[:1].upper()}{fix[1:]}. Or, if you no longer need that folder, remove it from FolderNames and "
            "Priorities. --allow-collision installs anyway. "
            + DS.renamed_hint([c for c in ids if c.field_id != plan.hub_field_id], registered))
        return 2, None
    if same:
        out("\n" + _say_same(same, folder))
    if DS.same_rooms_hide_us(same) and not allow_collision:
        err("\nABORT before install (no game files touched): the game would go on showing the other folder's rooms.")
        return 2, None

    # (1.6) wholesale-replace TARGET guard: a DIFFERENT mod already under that folder name. A folder THIS journey
    # deployed before carries our `.ff9journey` marker -> it is OURS (a re-fork may have changed campaign ids, so the
    # foreign-id heuristic alone would false-abort) -> overwrite freely; the snapshot below keeps it revertable.
    if live_root.is_dir():
        ours = _folder_is_ours(live_root, manifest)
        foreign_ids = set(DS.dictionary_ids_at(live_root).keys()) - set(DS.dictionary_ids_at(merged).keys())
        if foreign_ids and ours:
            shown = sorted(foreign_ids)
            out(f"  note: '{folder}' is this journey's prior deploy ({_JOURNEY_MARKER} matches); its now-stale id(s) "
                f"{shown[:8]}{'...' if len(shown) > 8 else ''} (e.g. a re-forked campaign) will be replaced.")
        elif foreign_ids and not allow_collision:
            shown = sorted(foreign_ids)
            err(f"\nABORT (no game files touched): folder '{folder}' already holds an UNRELATED mod (no "
                f"'{_JOURNEY_MARKER}' marker for this journey) -- it registers field ids "
                f"{shown[:8]}{'...' if len(shown) > 8 else ''} this journey doesn't. Pick a different single_folder "
                f"NAME, remove that folder, or pass allow_collision=True to overwrite it.")
            return 2, None

    # (2) install: snapshot, script the snapshot-restore revert FIRST, then wholesale-replace -- all under
    # the FOLDER lock (<game>/<folder>.ff9lock, OUTSIDE the folder): without it a concurrent field deploy's
    # LOCKED rewrite can land between snapshot and rmtree and be silently destroyed. A TIMEOUT aborts loudly.
    try:
        with fsutil.locked_mod_folder(live_root):
            live_root.mkdir(parents=True, exist_ok=True)
            snap = Path(backups_dir) / f"{folder}.pre-journey.{stamp}"
            snap.parent.mkdir(parents=True, exist_ok=True)
            if snap.exists():
                shutil.rmtree(snap, ignore_errors=True)
            shutil.copytree(live_root, snap)
            rev = reverts_dir / "revert_journey_single_folder.py"
            rev.write_text(_render_folder_revert(live_root, snap, stamp), encoding="utf-8", newline="\n")
            undo.add(str(rev))
            _lost = _regs_wiped(ModLayout(live_root), merged, J.taken_out(manifest))   # model-anim-new between two deploys
            #                                                                            (the snapshot brings it back)
            if _lost:
                out("  !! " + _wiped_regs_warning(_lost, "merged dist"))
            if _quiet := _songs_wiped(live_root, merged):
                out("  !! " + _quiet)
            try:
                new_game = _new_game_entry(live_root) if target is None else (None, {})
                shutil.rmtree(live_root, ignore_errors=True)
                shutil.copytree(merged, live_root)
                _keep_new_game(game, folder, new_game, out)
            except OSError as e:
                return _abort(f"install copy failed mid-write ({e}) -- run the revert to restore the snapshot")
    except fsutil.FileLockTimeout as e:
        err(f"\n{e}")
        return _abort(f"could not take the folder lock for '{folder}' -- another session's deploy/revert "
                      f"holds it; nothing was installed. Re-run once it finishes")
    out(f"=== 2. installed merged dist -> {live_root}  (snapshot {snap.name}) ===")

    # (3) cross-campaign links -- all .eb live in the ONE merged folder now.
    out("\n=== 3. links ===")
    link_rev, links_ok = _run_links(plan, game, stamp, backups_dir=backups_dir, reverts_dir=reverts_dir,
                                    mod_folder_override=folder, out=out)
    undo.add(link_rev)
    if not links_ok:
        return _abort("a cross-campaign link did not apply (see !! above)")

    # (4) the game's mod list
    out("\n=== 4. the game's mod list ===")
    listed, unlist = _switch_on(game, [folder], top=True, leave=no_mod_list, backups_dir=backups_dir, stamp=stamp, out=out)
    if unlist:
        undo.add(_unlist_script(unlist, reverts_dir))
    share_songs(game, [folder], listed, backups_dir=backups_dir, stamp=stamp, out=out)

    # (5) OPTIONAL New Game -> the merged folder (single-owner).
    if target is not None:
        out(f"\n=== 5. New Game -> {what} (field {target}, folder {folder}) ===")
        res = _ng.wire_from_stock(game, target, mod_folder=folder, also=[folder], backups_dir=backups_dir,
                                  reverts_dir=reverts_dir, verbose=(out is print))
        if not res["ok"]:
            return _abort("New-Game wiring (wire_from_stock) failed"
                          + (f": {res['error']}" if res.get("error") else ""))
        undo.add(_capture_path(res["revert"], reverts_dir, "revert_journey_newgame.py"))
    else:
        out("\n=== 5. New Game: SKIPPED (newgame='hub'|'entry' to opt in) ===")

    _manual_steps(out, listed, _RELAUNCH, f"New Game lands on field {target}; PLAYTEST." if target is not None else
                  f"Reach the hub via ~ -> Warp {plan.hub_field_id} (New Game UNCHANGED). PLAYTEST.",
                  *_still_on(manifest, game, [folder], order))
    _say_start(plan, newgame, out)
    out(f"Revert EVERYTHING (reverse order): py {undo.script}")
    return 0, str(undo.script)


def deploy_journey(journeys, *, game=None, apply=False, newgame="none", apply_links=False, single_folder="",
                   allow_collision=False, hub_out=None, allow_reflow=False, no_mod_list=False,
                   backups_dir, reverts_dir, verbose=True) -> dict:
    """Deploy (or dry-run) a multi-campaign journey manifest. SAFE BY DEFAULT: with ``apply=False`` it lints +
    prints the resolved namespace + the ordered deploy playbook and touches nothing. ``apply=True`` runs the
    whole playbook in one shot (each campaign -> links -> hub -> the game's mod list, unless ``no_mod_list`` -> optional
    New Game) with ONE unified revert. All of it goes into ONE mod folder, ``single_folder`` (``""`` = named after the hub);
    None = every campaign goes into its own, and so does the hub. ``apply_links`` re-applies only the cross-campaign link
    rewrites, where the game has the rooms. Returns ``{ok, rc, revert}``."""
    from . import journey as J
    out, err = _emit(verbose)
    report: dict = {"ok": False, "rc": 2, "revert": None}
    jpath = Path(journeys)
    game = game if game is not None else _game_or_none()
    try:
        manifest = J.load_journeys(jpath)
        # every room, before the first campaign is installed: the build of a later one would stop half way
        errors, warnings = J.lint_manifest(manifest, rooms=True, game=game, one_folder=single_folder is not None)
    except (J.JourneyError, FileNotFoundError, ValueError) as e:
        err(str(e))
        return report
    for w in warnings:
        out("  warn:", w)
    if errors:
        err("journey lint FAILED:")
        for e in errors:
            err("  error:", e)
        return report

    plan = J.build_deploy_plan(manifest, newgame=newgame)
    out(J.render_journey_plan(manifest))
    skipped = _start_skipped(plan, newgame)
    if skipped:
        out("  warn:", skipped)
    if not allow_reflow and (apply or not apply_links):
        made = [(s.campaign_path.parent / "dist", _step_numbers(s)) for s in plan.campaign_steps]
        moved = moved_numbers({"members": [m for _dist, one in made for m in one["members"]]}, game,
                              [_single_folder_name(manifest, single_folder)] if single_folder is not None else plan.folders,
                              last=made)
        if moved:
            err(f"\n{_stops(apply)}: {moved}")
            return report

    if apply:
        if single_folder is not None:
            rc, rev = _apply_journey_single(manifest, plan, game=game, newgame=newgame, single_folder=single_folder,
                                            allow_collision=allow_collision, hub_out=hub_out,
                                            backups_dir=backups_dir, reverts_dir=reverts_dir, out=out, err=err,
                                            allow_reflow=allow_reflow, no_mod_list=no_mod_list)
        else:
            rc, rev = _apply_journey(manifest, plan, game=game, newgame=newgame, hub_out=hub_out,
                                     backups_dir=backups_dir, reverts_dir=reverts_dir, out=out, err=err,
                                     allow_reflow=allow_reflow, no_mod_list=no_mod_list)
        report.update(ok=(rc == 0), rc=rc, revert=rev)
        return report

    if apply_links:
        if game is None:
            err("no FF9 install found -- can't apply link rewrites.")
            return report
        stamp, whole = _stamp(), _single_folder_name(manifest, single_folder)
        rev, _ok = _run_links(plan, game, stamp, backups_dir=backups_dir, reverts_dir=reverts_dir, out=out,
                              mod_folder_override=whole if _folder_is_ours(Path(game) / whole, manifest) else None)
        if rev:
            out(f"link rewrites applied. RELAUNCH + PLAYTEST.  revert: py {rev}")
        report.update(ok=True, rc=0, revert=rev)
        return report

    # --- dry-run: the playbook ---
    problem = _newgame_landing(plan, newgame)[2]
    if problem:                                     # what --apply would refuse, the dry run refuses too
        err(f"--apply would stop here: {problem}.")
        return report
    folder = _single_folder_name(manifest, single_folder) if single_folder is not None else ""
    hub_o = str(manifest.hub_room or hub_out or jpath.parent / "hub.field.toml")
    listed = game and modlist.plan(game, [folder] if folder else plan.folders, top=True, leave=no_mod_list)
    out(J.render_deploy_playbook(manifest, hub_toml=hub_o, journeys_ref=str(jpath), one_folder=folder, newgame=newgame,
                                 listed=modlist.told(listed, done=False) if listed else ()))
    if plan.folder_conflicts and not folder:
        return report
    if game is not None:
        col = J.preflight_collisions(plan, game, hub_name=manifest.hub.get("name") if manifest.hub else None,
                                     one_folder=folder, order=list(listed.after.names))
        rep = J.render_collision_report(col)
        if rep:
            out(rep + "\n")
        if col.has_blockers and not (folder and allow_collision):
            err("--apply would stop here, see above.")
            return report
    out("DRY-RUN -- no game files touched. Re-run with --apply to install all of it, with one revert script."
        + (" --separate-folders gives every campaign a mod folder of its own instead." if folder else ""))
    report.update(ok=True, rc=0)
    return report
