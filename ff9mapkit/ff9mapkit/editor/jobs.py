"""tk-free build / deploy / import job layer -- the backend the GUIs are a view over.

The Build & Deploy and FFIX Import flows are forms + a subprocess stream + a verdict. This module holds
the *non-view* parts of both so the Qt Workspace (and a test) can reuse them verbatim, with no tk and no
Qt: the file-kind detector, the deploy-target reader, the deployed-field lister, and the argv builders
for every shell-out (the ``ff9mapkit import ...`` line, the ``tools/deploy_*.py`` deploys, the reverts).

The deploy *tools* live at the REPO root (``tools/``), not inside the kit package, so the argv builders
take ``repo_root`` rather than hardcoding a checkout path. ``detect_game_mod`` / ``detect_deployed_fields``
go through :mod:`..config` (the install resolver); the former also takes the checkout, for its deploy pin.
"""

from __future__ import annotations

import datetime
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path


# --------------------------------------------------------------------------- file-kind detection
def _why(e) -> str:
    """An exception as words for a reason line: a missing key named as one (a bare KeyError reads ``'toml'``)."""
    if isinstance(e, KeyError) and e.args:
        return f"a row is missing its required key {e.args[0]!r}"
    return str(e) or type(e).__name__


class Unreadable(str):
    """Why a project file is kind ``'invalid'``, in plain words -- a ``str``, so a consumer says it as it is --
    and ``claimed``: the kind its top table says it is (``'campaign'`` / ``'journey'``), or None when it says
    none (it does not parse, or it is ``[[field]]`` rows with no ``[campaign]``). Only undoing a deploy reads
    ``claimed``: that runs the kind's revert script, which never reads the file, so a campaign.toml broken
    AFTER its deploy does not block undoing that deploy."""

    claimed = None

    def __new__(cls, reason, claimed=None):
        s = super().__new__(cls, reason)
        s.claimed = claimed
        return s


def detect_kind(path):
    """``('campaign', plan)`` | ``('journey', manifest)`` | ``('battle', None)`` | ``('field', None)`` |
    ``('invalid', reason)`` -- ``reason`` an :class:`Unreadable` (a str, with the kind the file claims).

    The file is PARSED ONCE (``tomlcache.load_toml``, the cache ``load_campaign`` then reads from) and the
    kind is read off its TOP table: ``[campaign]`` -> campaign, ``[hub]`` / ``[[journey]]`` -> journey,
    ``[battlemap]`` -> battle, else a field.toml (the four are table-disjoint). A file that does not parse,
    or that IS a campaign or journey but does not load as one, is ``'invalid'`` with the reason in plain
    words -- every loader error used to be swallowed, so a campaign.toml with one bad row fell through to
    ``'field'`` and its Check ran a FIELD check that reported "missing [field]" instead of the bad row.
    So is a ``[[field]]`` row list with no ``[campaign]`` table (a campaign that lost its header): a
    field.toml's ``[field]`` is one table, never a list. Never raises. Mirrors the journey front door."""
    name = Path(path).name
    try:
        from ..tomlcache import load_toml
        data = load_toml(path)
    except (OSError, ValueError) as e:                       # TOMLDecodeError / non-UTF-8 are ValueErrors
        return "invalid", Unreadable(f"{name} could not be read as TOML: {_why(e)}")
    if "campaign" in data:
        try:
            from ..campaign import load_campaign
            return "campaign", load_campaign(path)
        except Exception as e:                               # noqa: BLE001 -- said, never swallowed
            return "invalid", Unreadable(f"{name} is a campaign file ([campaign]) but it does not load: "
                                         f"{_why(e)}", "campaign")
    if "hub" in data or "journey" in data:
        try:
            from ..journey import load_journeys
            return "journey", load_journeys(path)
        except Exception as e:                               # noqa: BLE001 -- said, never swallowed
            return "invalid", Unreadable(f"{name} is a journeys file ([hub] / [[journey]]) but it does not "
                                         f"load: {_why(e)}", "journey")
    if "battlemap" in data:
        return "battle", None
    if isinstance(data.get("field"), list):
        return "invalid", Unreadable(f"{name} has [[field]] rows but no [campaign] table: a campaign.toml "
                                     f"needs its [campaign] table, and a field.toml has one [field] table, not a list")
    return "field", None


def field_id_name(path):
    """``(id, name)`` from a field.toml's ``[field]`` table, or ``(None, None)`` -- a light parse."""
    try:
        d = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        f = d.get("field", {}) or {}
        return (f.get("id"), f.get("name"))
    except Exception:
        return (None, None)


def field_inplace_target(path):
    """For a VERBATIM fork of a REAL field, the in-place deploy target: a dict
    ``{donor, name, text_block, is_forest}`` -- deploy the fork under the donor's OWN id (so the engine
    loads it in place of the real field, keeping any id-hardcoded behaviour like the Chocobo HUD), keeping
    the donor's registered text block (``EVENT_ID_TO_MES`` -- the HUD zone gate for the forests). Returns
    ``None`` when the project isn't a verbatim fork of a real field (nothing to deploy in place). ``name``
    is the fork's own name (the FieldScene FBG-override; the HUD keys on id + zone, not name)."""
    try:
        d = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None
    vb = d.get("verbatim_eb") or {}
    donor = vb.get("donor")
    if not isinstance(donor, int) or donor >= 4000:            # only a fork of a real (locked-band) field
        return None
    f = d.get("field", {}) or {}
    from .._fieldtext import EVENT_ID_TO_MES
    tb = EVENT_ID_TO_MES.get(donor, f.get("text_block") or 1073)
    from ..build import startup_rewrites_story
    return {"donor": donor, "name": f.get("name") or Path(path).stem,
            "text_block": tb, "is_forest": donor in (2950, 2951, 2952),
            "startup": startup_rewrites_story(d) == donor}     # in place, its [startup] rewrites players' story


def hub_room_target(path):
    """For the room that is the hub of a ``journeys.toml``, or the campaign.toml of the campaign that is: ``{"folder": the mod
    folder in which the game has that hub}`` (:func:`ff9mapkit.deploy.hub_in_game`; None = not installed yet). A journey's
    deploy gives its hub a folder of its own, above the one that single rooms are deployed into, so a copy there would never
    show. ``None`` for any other field or campaign."""
    try:
        from ..journey import hub_of, hub_with
        manifest = hub_with(Path(path).parent) if Path(path).name == "campaign.toml" else hub_of(path)
    except Exception:                                        # noqa: BLE001 -- its own check says what is wrong with it
        return None
    if manifest is None:
        return None
    try:
        from .. import config, deploy
        return {"folder": deploy.hub_in_game(config.find_game_path(), manifest)}
    except Exception:                                        # noqa: BLE001 -- no install to ask
        return {"folder": None}


def room_shown_from(mod_folder, field_id, name, *, path=None, repo=None) -> str:
    """The other mod folder that the game would go on showing this room from after a deploy into ``mod_folder``
    (:func:`ff9mapkit.deploystack.shown_instead`): where a change to it has to go. ``""`` for none, and without an install
    to ask. A folder that somebody named (``$FF9_MOD_FOLDER``, or the pin of the checkout ``repo``) is judged by the mod
    list as the deploy leaves it, with that folder in it. The shared default is not, as in ``deployfield._folder``.
    ``path`` = the room's file: its campaign knows what the room was called before."""
    if field_id is None or not name:
        return ""
    try:
        from .. import config, deploystack, journey, modlist
        game, room = config.find_game_path(), journey.member_of(path) if path else None
        order = list(modlist.plan(game, [mod_folder]).after.names) if config.chosen_mod_folder(start=repo) else None
        same = deploystack.shown_instead(game, mod_folder, field_id, (name, *(room.was if room else ())), order)
        return same.other_folder if same else ""
    except Exception:                                        # noqa: BLE001 -- the deploy says what is wrong
        return ""


def battle_folder(battle, mod_folder, *, repo=None) -> str:
    """The mod folder that a battle deployed by itself goes into (:func:`ff9mapkit.battle.deploy.folder_for`): the one that
    ``$FF9_MOD_FOLDER`` or the pin of the checkout ``repo`` names, else where the game has the battle or the rooms of its
    campaign. ``mod_folder`` where that can't be told."""
    try:
        from .. import config
        from ..battle.deploy import folder_for
        return folder_for(battle, config.chosen_mod_folder(start=repo))[0]
    except Exception:                                        # noqa: BLE001 -- the deploy says what is wrong
        return mod_folder


def current_newgame_target(mod_folder):
    """Where a deployed field-70 New-Game override points -- the field id New Game lands on -- or ``None``
    when no override is deployed under ``mod_folder`` (or it can't be parsed).

    ``mod_folder`` is the on-disk mod-folder DIRECTORY (e.g. ``<game>/FF9CustomMap``), not just its name.
    Pure + side-effect-free (reads one ``.eb.bytes`` file, writes nothing), so it is unit-testable against
    a scratch tree. Used to NAME the New-Game casualty a wholesale campaign/journey deploy would silently
    wipe (that deploy wholesale-replaces the mod folder, taking the override with it). Returns the first
    ``Field()`` warp in the override's Main_Init -- the current New-Game destination. Never raises."""
    try:
        from ..newgame import entry_target
        return entry_target(Path(mod_folder))
    except Exception:                                        # noqa: BLE001 -- bad path / import failure -> None
        return None


def newgame_entries(game_dir):
    """Every New Game entry of the install (:func:`ff9mapkit.newgame.entries`); ``[]`` when it cannot be read."""
    try:
        from ..newgame import entries
        return entries(game_dir) if game_dir else []
    except Exception:                                        # noqa: BLE001 -- a status line never raises
        return []


def newgame_status(entries) -> str:
    """One line on where New Game goes, from :func:`newgame_entries`. It reads the whole folder list: a hub's entry is
    in the hub's own mod folder, and looking in FF9CustomMap alone called that "the stock opening"."""
    for folder, field, loaded in entries:
        if loaded:
            where = "" if folder == "FF9CustomMap" else f" ({folder})"
            return (f"New Game currently points at field {field}{where}." if field is not None else
                    f"New Game currently runs a script in {folder} that the kit cannot read.")
    waiting = "".join(f" {folder} has an entry to field {field}, but Memoria.ini does not load that folder yet."
                      for folder, field, _loaded in entries if field is not None)
    return "New Game currently uses the stock opening" + (f".{waiting}" if waiting else " (no custom entry deployed).")


def newgame_target_problem(game_dir, field_id):
    """Why New Game must not be pointed at ``field_id`` in the install ``game_dir`` -- the sentence the job itself would
    stop with (:func:`ff9mapkit.newgame.target_problem`, then :func:`~ff9mapkit.newgame.entry_folder`), asked before the
    author is asked to confirm. ``None`` when it may, or when the install cannot be read (the job then says so)."""
    try:
        from ..newgame import entry_folder, target_problem
        return target_problem(game_dir, int(field_id)) or entry_folder(game_dir, int(field_id))[1]
    except Exception:                                        # noqa: BLE001 -- a pre-check never blocks the button
        return None


# --------------------------------------------------------------------------- install / deploy targets
def detect_game_mod(repo_root=None):
    """The mod folder an INSTALL lands in -- ``<game>/<folder>`` -- or ``None`` if the install can't be found.
    The folder follows the documented order (``$FF9_MOD_FOLDER`` > the checkout's ``.ff9deploy.toml`` >
    ``FF9CustomMap``), keyed on ``repo_root`` (the tab's checkout; ``None`` = the CWD, like the CLI verbs).
    It used to be a hardcoded ``FF9CustomMap``: a worktree that pinned its own folder still INSTALLED into
    the shared default -- the exact collision the pin exists to prevent."""
    try:
        from .. import config
        return config.find_game_path() / config.resolve_mod_folder(start=repo_root)
    except Exception:
        return None


def detect_deploy_target(repo_root):
    """``(mod_folder, field_id)`` for this worktree -- the test slot the field deploy and battle deploy
    write into. ``mod_folder`` follows :func:`config.resolve_mod_folder`'s documented order keyed on the
    checkout (``$FF9_MOD_FOLDER`` > ``<repo_root>/.ff9deploy.toml`` > ``FF9CustomMap``) -- the order
    ``tools/deploy_field.py`` lands in, so the tab never names one folder and deploys into another.
    ``field_id`` is the pin's ``id`` as an int, or ``None`` when absent, non-numeric or a bool -- never a
    falsy value a caller's ``or 4003`` would silently turn into the SHARED sandbox under a 'pinned' label.

    ``field_id`` is a HUMAN-VISIBLE default: it renames the Build tab's "Test slot NNNN" radio for whoever
    launches the Workspace from this checkout -- and that is the human. A session that pins ``id`` here
    retargets the human's tab (CLAUDE.md §3's costliest incident: the owner's next deploy landed in a
    scratch slot and wiped a room mid-playtest). Pin ``mod_folder``; pass ``--id`` per deploy instead."""
    from .. import config
    mod, fid = config.resolve_mod_folder(start=repo_root), None      # the ONE folder order (soft on a bad pin)
    f = Path(repo_root) / ".ff9deploy.toml"
    if f.is_file():
        try:
            raw = tomllib.loads(f.read_text(encoding="utf-8")).get("id")
            if raw is not None and not isinstance(raw, bool):
                fid = int(raw)
        except Exception:
            fid = None
    return mod, fid


def has_deploy_tools(repo_root) -> bool:
    """True if the deploy SCRIPTS (``tools/deploy_field.py`` etc.) are present -- i.e. this is a repo checkout,
    not an installed wheel (the wheel ships no ``tools/``). The Workspace uses it to pick which flavor of each
    deploy and revert runs: the repo's ``tools/`` scripts on a checkout, the package CLI (``*_pkg_argv``) on an
    installed copy."""
    return (Path(repo_root) / "tools" / "deploy_field.py").is_file()


def resolve_dev_repo(default_repo):
    """The repo root the Workspace should use for the DEV deploy loop (the debug-menu test slot + ``tools/``).

    Lets an INSTALLED Workspace light up dev mode against a source checkout, in precedence order:
      1. ``$FF9_REPO`` -- if it points at a checkout (explicit opt-in; wins even over a repo launch);
      2. ``default_repo`` -- if it already is a checkout (the normal ``apps/ff9_workspace.pyw`` launch);
      3. a walk UP from the current directory -- an installed launcher started from inside a checkout;
      4. else ``default_repo`` unchanged -- stay in installed / end-user mode (no test slot).
    Always returns a ``Path``. An ``$FF9_REPO`` that isn't a checkout is ignored (never silently breaks)."""
    import os
    env = os.environ.get("FF9_REPO")
    if env and has_deploy_tools(env):
        return Path(env)
    if has_deploy_tools(default_repo):
        return Path(default_repo)
    try:
        cwd = Path.cwd()
        for cand in (cwd, *cwd.parents):
            if has_deploy_tools(cand):
                return cand
    except OSError:                      # cwd deleted / unreadable -> just fall back
        pass
    return Path(default_repo)


# --------------------------------------------------------------------------- the shared undo home
# TWO roots, deliberately distinct -- the same split ``tools/deploy_field.py`` makes internally between its
# ``_REPO`` and ``_MAIN``. The tool SCRIPTS run from the checkout the Workspace was launched from (a
# worktree runs ITS OWN code, which is the point of a worktree), but the ``backups/`` + ``tools/scroll_out/``
# they write into live in the MAIN repo: a worktree is ephemeral, so an undo parked in one evaporates while
# the live game install keeps the deploy (project-ff9-worktree-parked-backups). Launched from a worktree,
# a GUI that looked in its own scroll_out saw an EMPTY ledger and every Revert button missed.
#
# We ASK the checkout's own ``tools/repo_root.py`` instead of re-deriving the rule here, because two
# implementations of "where does the undo live" is the very defect being fixed one layer up -- and a
# checkout too old to HAVE repo_root.py falls back to answering itself, which is exactly where that
# checkout's tools write. The package cannot simply import it: it is a repo-only ``tools/`` module and is
# deliberately dependency-free (``tools/restore_memoria_dll.py`` imports it with no kit on sys.path).
_MAIN_REPO: dict = {}      # str(repo_root) -> Path. Keyed on the INPUT: a bare process-wide memo of one
                           # answer is how a shared global rots (project-ff9-global-module-monkeypatch).


def _repo_root_module(repo_root):
    """The checkout's ``tools/repo_root.py`` loaded as a private module, or ``None`` when it is absent or
    unloadable. Never registered in ``sys.modules`` -- the tools import it under the bare name
    ``repo_root``, and this must not shadow or be shadowed by that."""
    p = Path(repo_root) / "tools" / "repo_root.py"
    if not p.is_file():
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("_ff9mapkit_tools_repo_root", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:                    # noqa: BLE001 -- a broken helper must never break the GUI
        return None


def main_repo_root(repo_root):
    """The MAIN repo for ``repo_root`` -- itself from the main checkout, the owning repo from a linked
    worktree. Falls back to ``repo_root`` unchanged when the resolver is absent or cannot answer (no git,
    not a repo, an installed copy with no ``tools/``), which is the pre-fix rooting and therefore still
    agrees with such a checkout's own scripts. Memoized per input; never raises."""
    key = str(repo_root)
    if key not in _MAIN_REPO:
        got = None
        mod = _repo_root_module(repo_root)
        if mod is not None:
            try:
                got = Path(mod.main_repo_root(start=Path(repo_root) / "tools", fallback=Path(repo_root)))
            except Exception:            # noqa: BLE001 -- ditto
                got = None
        _MAIN_REPO[key] = got if got is not None else Path(repo_root)
    return _MAIN_REPO[key]


def scroll_out_dir(repo_root) -> Path:
    """The revert cache every ``tools/deploy_*.py`` writes into -- the MAIN repo's ``tools/scroll_out``.
    ONE per machine, so a slot's revert is found no matter which worktree deployed it."""
    return main_repo_root(repo_root) / "tools" / "scroll_out"


def install_backups_dir(repo_root) -> Path:
    """Where a snapshot of live GAME-INSTALL state belongs -- the MAIN repo's ``backups/`` (Hard-Constraint
    §2's dir, kept off any ephemeral worktree)."""
    return main_repo_root(repo_root) / "backups"


def detect_deployed_fields(mod_folder):
    """``[(id, name), ...]`` of the FieldScene lines in the worktree mod folder's DictionaryPatch -- the
    fields whose encounter a battle-mint can repoint (the valid 'trigger field' choices)."""
    out = []
    try:
        from .. import config
        dp = config.find_game_path() / mod_folder / "DictionaryPatch.txt"
        if dp.is_file():
            for ln in dp.read_text(encoding="utf-8-sig").splitlines():
                p = ln.split()
                if p[:1] == ["FieldScene"] and len(p) >= 5:
                    out.append((p[1], p[4]))
    except Exception:
        pass
    return out


def scan_deployed_reverts(dict_patch, scroll_dir, *, install_live=None):
    """The 'Deployed here' ledger: every field registered in a mod folder's DictionaryPatch paired with
    the per-id undo script ``deploy_field`` wrote for it there (:func:`ff9mapkit.reverttmpl.undo_in`), plus the folder-wide
    campaign / New-Game reverts -- so a user can see and undo ANY accumulated deploy, not just the latest
    one the single Revert button reaches (the per-id scripts accumulate unlisted).

    Pure and side-effect-free (reads two paths, writes nothing -- a legacy install revert is upgraded only
    when it is RUN), so it is unit-testable against a scratch tree. ``dict_patch`` = the mod folder's
    DictionaryPatch.txt (or ``None`` -> no field rows); ``scroll_dir`` = ``tools/scroll_out`` (the revert
    cache, or ``None`` on an installed copy -> every script reads absent); ``install_live`` = the folder
    Install to game writes (its row is that folder's newest install undo; ``None`` -> any folder's).

    Returns a list of row dicts -- field rows first (DictionaryPatch order), then the folder-wide reverts
    newest-first by mtime::

        {"kind": "field"|"campaign"|"install"|"newgame", "id": str|None, "name": str,
         "script": str|None, "mtime": float|None}

    The ``install`` row's ``script`` is the newest at SCAN time; a caller that runs it later must
    re-resolve (an install whose build failed, or another Workspace's install, arms a newer one without
    refreshing anyone's ledger) -- ``BuildDoc.on_deployed_revert`` does.

    A row whose ``script`` is ``None`` has no undo script on disk -- the GUI renders it read-only
    informational (the registration is real; there is just nothing to run).
    """
    from ..reverttmpl import undo_in
    scroll = Path(scroll_dir) if scroll_dir else None

    def _script(fname):
        if scroll is None:
            return None
        p = scroll / fname
        return p if p.is_file() else None

    rows = []
    if dict_patch is not None:
        dp = Path(dict_patch)
        try:
            lines = dp.read_text(encoding="utf-8-sig").splitlines() if dp.is_file() else []
        except OSError:
            lines = []
        for ln in lines:
            p = ln.split()
            if p[:1] == ["FieldScene"] and len(p) >= 5:
                fid, name = p[1], p[4]
                s = undo_in(scroll, fid, dp.parent) if scroll and fid.isdigit() else None
                rows.append({"kind": "field", "id": fid, "name": name,
                             "script": str(s) if s else None,
                             "mtime": s.stat().st_mtime if s else None})
    # Folder-wide reverts (not per-id): the wholesale campaign deploy + the two New-Game wirings. Only the
    # ones that exist on disk become rows, newest first (mirrors latest_newgame_revert's mtime pick).
    extra = []
    for kind, label, fname in (("campaign", "campaign deploy", "revert_campaign.py"),
                               ("install", "Install to game", None),
                               ("newgame", "New Game entry", "revert_newgame_from_stock.py"),
                               ("newgame", "New Game retarget", "revert_newgame_retarget.py")):
        # the install's undo is per snapshot (revert_install_<tag>.py): the row runs the NEWEST one --
        # the same script the Build tab's Revert resolves, never a fixed name an older install left behind
        s = _script(fname) if fname else latest_install_revert(scroll, live=install_live)
        if s:
            extra.append({"kind": kind, "id": None, "name": label,
                          "script": str(s), "mtime": s.stat().st_mtime})
    extra.sort(key=lambda r: r["mtime"], reverse=True)
    return rows + extra


def latest_battle_revert(repo_root):
    """The most recently written ``tools/scroll_out/revert_battle_*.py``, or ``None``."""
    scroll = scroll_out_dir(repo_root)
    scripts = sorted(scroll.glob("revert_battle_*.py"), key=lambda p: p.stat().st_mtime, reverse=True)
    return scripts[0] if scripts else None


def latest_journey_revert(repo_root):
    """The most recently written journey revert script, or ``None``.

    A journey deploy writes ONE of two reverts depending on the mode: the full ``--apply`` one-shot writes the
    unified ``revert_journey.py``; a standalone ``--apply-links`` writes only ``revert_journey_links.py``. The
    GUI Revert button must undo the user's LAST journey action, so we pick the most-recently-modified of the
    two (mirrors :func:`latest_battle_revert`) -- never a stale unified revert left over from an earlier run."""
    scroll = scroll_out_dir(repo_root)
    cands = [p for p in (scroll / "revert_journey.py", scroll / "revert_journey_links.py") if p.is_file()]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


# --------------------------------------------------------------------------- import argv (FFIX Import)
def import_args(field, *, out, field_id, name=None, art="native", carry_npcs=True, carry_text=True,
                dialogue_stubs=False, save_moogle=False, verbatim=False,
                swap_player=None, neutralize_gestures=False, close_exits=False):
    """The ``ff9mapkit import ...`` argv for a field fork (no ``py -m ff9mapkit`` prefix).

    ``verbatim`` = the TRUEST fork (``--verbatim``): ship the donor's whole ``.eb`` + ``.mes`` and run the
    real logic (story gating, rotating cast, real doors -- the proven faithful path, docs/FORK_FIDELITY.md).
    It implies ``--native`` and carries every NPC/prop/line itself, so the ``art``/carry options DON'T apply
    and we emit ONLY ``--verbatim`` (a short, honest command). ``art``/carry below are the RE-AUTHORABLE path:
    ``art`` is 'native' (--native) / 'borrow' (neither flag) / 'editable' (--editable); the carry flags map to
    the fidelity options, and --carry-text / --save-moogle imply --graft-player-funcs (kit-enforced, passed
    explicitly so the command reads honestly).

    ``swap_player`` (--swap-player WHO) changes who you WALK as -- a playable name or any GEO model; it implies
    ``--verbatim`` in the CLI, so the flags go BEFORE the verbatim early-return (they apply to either path).
    ``neutralize_gestures`` (--neutralize-gestures) rewrites the swapped rig's scripted gestures to idle; the
    CLI requires it be paired with ``swap_player`` (the GUI guards this before building the argv).

    ``close_exits`` (--close-exits) writes every imported ``[[gateway]]`` with ``blocked = true`` -- the
    player is turned back instead of warped, until you open each exit you retarget. RE-AUTHORABLE only: the
    CLI refuses it with --verbatim (a verbatim fork's exits are the donor's own script), so it is dropped
    on the verbatim early-return like the other carry options."""
    args = ["import", str(field), "--out", str(out), "--id", str(field_id)]
    if name:
        args += ["--name", str(name)]
    if swap_player:
        args += ["--swap-player", str(swap_player)]
    if neutralize_gestures:
        args.append("--neutralize-gestures")
    if verbatim:
        args.append("--verbatim")
        return args
    if art == "native":
        args.append("--native")
    elif art == "editable":
        args.append("--editable")
    if carry_npcs or carry_text or save_moogle:
        args.append("--graft-player-funcs")
    if carry_text:
        args.append("--carry-text")
    if dialogue_stubs:
        args.append("--dialogue")
    if save_moogle:
        args.append("--save-moogle")
    if close_exits:
        args.append("--close-exits")
    return args


def import_chain_args(seeds, *, out=None, whole_zone=True, ids=None, verbatim=True, id_base=None,
                      name_prefix=None, fresh_ids=False, flags_per_field=None, max_fields=None,
                      campaign_name=None, swap_player=None, neutralize_gestures=False):
    """The ``ff9mapkit import-chain ...`` argv for forking a CONNECTED REGION (a multi-field chain) into ONE
    campaign -- the workflow behind the disc-1 opening, now a GUI action.

    ``seeds`` is the raw seed string ('300', '50,100,64', or an FBG substring). With no ``out`` it's the
    DRY-RUN (prints the blast radius + coverage, touches nothing) -- the region analogue of fork-report.
    ``ids`` (a compact range string, e.g. '100-117') scopes the fork to an EXPLICIT id set -- one story-state
    cluster of a revisited zone, not all its visits; it takes precedence over and suppresses ``whole_zone``.
    Otherwise ``whole_zone`` seeds every field in each seed's zone (catches cutscene-only screens the door-walk
    misses; it also auto-raises the walk's --max-fields to fit). ``verbatim`` ships each member's real .eb +
    .mes so the chain runs the real logic. STABLE IDS are the kit DEFAULT (re-forking into an existing ``out``
    reuses its donor->id+name map so in-fork saves survive) -- ``fresh_ids`` opts out (re-number from scratch).

    ``swap_player`` (--swap-player WHO) plays the WHOLE chain as one character/model (implies --verbatim);
    ``neutralize_gestures`` (--neutralize-gestures) stands cleanly through cutscene gestures (requires a swap;
    the GUI guards that before building the argv)."""
    args = ["import-chain", str(seeds)]
    if ids:                                # explicit cluster wins over whole-zone (the two are mutually exclusive)
        args += ["--ids", str(ids)]
    elif whole_zone:
        args.append("--whole-zone")
    if verbatim:
        args.append("--verbatim")
    if swap_player:
        args += ["--swap-player", str(swap_player)]
    if neutralize_gestures:
        args.append("--neutralize-gestures")
    if out:
        args += ["--out", str(out)]
    if id_base is not None:
        args += ["--id-base", str(id_base)]
    if name_prefix:
        args += ["--name-prefix", str(name_prefix)]
    if flags_per_field is not None:
        args += ["--flags-per-field", str(flags_per_field)]
    if max_fields is not None:
        args += ["--max-fields", str(max_fields)]
    if campaign_name:
        args += ["--campaign-name", str(campaign_name)]
    if fresh_ids:
        args.append("--fresh-ids")
    return args


# --------------------------------------------------------------------------- Install-to-game backup law
def _stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


#: The Install-to-game revert scripts are named PER SNAPSHOT (``revert_install_<tag>.py``), so a failed or
#: refused snapshot can never leave an OLDER install's script answering for a newer install. The bare
#: ``revert_install.py`` is the pre-stamp (legacy) name, still read so an install made before the change
#: stays undoable.
INSTALL_REVERT_PREFIX = "revert_install_"
_LEGACY_INSTALL_REVERT = "revert_install.py"
_SNAP_TAG = re.compile(r"^\d{8}-\d{6}(?:-\d+)?$")       # backups/<tag>/<mod name>/ -- a pre-install snapshot


def _kit_root() -> Path:
    """The directory that CONTAINS the running ``ff9mapkit`` package -- what a generated revert puts on
    ``sys.path`` to import :func:`..fsutil.locked_mod_folder`."""
    return Path(__file__).resolve().parents[2]


def _install_revert_text(live, snap, *, kit, fallback_kit) -> str:
    """The text of an Install-to-game revert script. Every data value is a ``repr()`` literal (the
    reverttmpl contract: a path can never break out of, let alone into, the generated code).

    COPY-THEN-SWAP UNDER THE FOLDER LOCK. The old revert ran ``rmtree(LIVE)`` and then
    ``copytree(SNAP, LIVE)`` with no lock, so a failure mid-copy (a full disk, a file the game holds open)
    left NO mod folder at all, and a concurrent deploy could land inside the window. Now: the snapshot is
    copied to a staging folder first; only a complete copy is swapped in, by two renames (live aside, copy
    in), and a failed second rename puts the live folder back. The staging folder ``<LIVE>.ff9revert``
    holds only ``new/`` and ``old/`` at its top level, so the Memoria launcher -- which activates any
    mod-SHAPED folder it finds in the game dir (project-ff9-launcher-activates-new-folders) -- never takes
    a leftover for a mod. A snapshot that has gone missing changes NOTHING (the old script deleted the live
    folder in that case).

    ``STAGE/old`` is NEVER deleted unless the swap completed: once the live folder has been renamed aside,
    ``old/`` may be the only copy of what it held. A failure after that rename -- or a live folder some other
    writer re-created inside the swap window -- leaves ``old/`` where it is and names it; a later run that
    finds an ``old/`` refuses and names it too, instead of clearing the staging folder."""
    return f'''"""Revert an Install-to-game: put the mod folder back exactly as it was before the install.

Copy-then-swap under the kit's mod-folder lock -- a failure before the swap leaves the live folder as it
is, never half-deleted. Generated by ff9mapkit (editor/jobs.py)."""
import os, shutil, sys
LIVE = {str(live)!r}
SNAP = {str(snap) if snap else None!r}
for _k in ({str(fallback_kit)!r}, {str(kit)!r}):     # the kit that wrote this first; the main repo's if it is gone
    if os.path.isdir(os.path.join(_k, "ff9mapkit")):
        sys.path.insert(0, _k)
from ff9mapkit.fsutil import locked_mod_folder
STAGE = LIVE + ".ff9revert"         # top level holds only new/ + old/ -> never mistaken for a mod folder
NEW, OLD = os.path.join(STAGE, "new"), os.path.join(STAGE, "old")
if SNAP is not None and not os.path.isdir(SNAP):
    sys.exit("error: the pre-install backup is missing (" + SNAP + "), so nothing was changed in " + LIVE)
with locked_mod_folder(LIVE):
    if os.path.isdir(OLD):          # an earlier revert stopped part-way: OLD may be the only copy of what it held
        if os.path.isdir(LIVE):
            sys.exit("error: an earlier revert left " + OLD + " behind (the content it replaced in " + LIVE
                     + "), so nothing was changed. Keep whichever of the two you need, delete the other, "
                     "then run Revert again.")
        sys.exit("error: an earlier revert stopped part-way, and the content of " + LIVE + " is at " + OLD
                 + ", so nothing was changed. Move it back to " + LIVE + " by hand, then run Revert again.")
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)                       # an interrupted COPY (new/ only): nothing the backup lacks
    os.makedirs(STAGE)
    try:
        if SNAP is not None:
            shutil.copytree(SNAP, NEW)             # the whole copy lands BEFORE the live folder is touched
        if os.path.isdir(LIVE):
            os.rename(LIVE, OLD)                   # fails whole (e.g. the game holds a file open): live kept
        if SNAP is not None:
            try:
                os.rename(NEW, LIVE)
            except BaseException:
                if os.path.isdir(OLD) and not os.path.exists(LIVE):
                    os.rename(OLD, LIVE)           # roll back: the live folder is never left missing
                raise
    except BaseException as e:
        shutil.rmtree(NEW, ignore_errors=True)
        why = f"{{type(e).__name__}}: {{e}}"
        if os.path.isdir(OLD):      # the live content was moved aside and is still there: NEVER delete it
            if os.path.exists(LIVE):    # another writer re-created LIVE inside the swap window
                sys.exit(f"error: could not revert {{LIVE}} ({{why}}); another program re-created it during the "
                         f"revert, so its previous content was kept at {{OLD}} -- keep whichever you need")
            sys.exit(f"error: could not revert {{LIVE}} ({{why}}); its content is at {{OLD}} -- move it back by hand")
        shutil.rmtree(STAGE, ignore_errors=True)
        sys.exit(f"error: could not revert {{LIVE}} ({{why}}) -- the live folder was left as it was")
    had_live = os.path.isdir(OLD)
    shutil.rmtree(STAGE, ignore_errors=True)
    if os.path.isdir(STAGE):
        print("note: could not delete the replaced copy at", STAGE, "-- delete it by hand once the game is closed")
if SNAP is not None:
    print("restored", LIVE)
elif had_live:
    print("removed", LIVE, "(the install created it)")
else:
    print("nothing to revert:", LIVE, "does not exist")
'''


def _install_snapshot_tag(stamp, backups_dir, reverts_dir, name):
    """The first ``<stamp>`` / ``<stamp>-2`` / ... whose snapshot dir, in-progress copy and revert script
    are ALL free -- a one-second stamp is shared by two installs inside a second, and a backup or a revert
    is never overwritten (fsutil.backup_copy's law)."""
    for n in range(1, 1000):
        tag = stamp if n == 1 else f"{stamp}-{n}"
        snap = backups_dir / tag / name
        if not (snap.exists() or snap.with_name(name + ".partial").exists()
                or (reverts_dir / f"{INSTALL_REVERT_PREFIX}{tag}.py").exists()):
            return tag
    raise FileExistsError(f"no free snapshot name for {stamp} under {backups_dir}")


def install_snapshot(mod_folder, backups_dir, reverts_dir, *, on_wait=None):
    """Honor Hard-Constraint §2 (back up before editing any game file) on an 'Install to game' write:
    snapshot the WHOLE live mod folder and emit a standalone ``revert_install_<tag>.py`` that restores it.
    Returns ``(snapshot_dir | None, revert_script)``; RAISES ``OSError`` (a
    :class:`..fsutil.FileLockTimeout` included) with the reason when the backup cannot be completed, and
    then leaves NO new revert script behind -- the install must not run (see :mod:`.installjob`).
    ``on_wait()`` is called once, before waiting, when another process holds the folder lock (the wait can
    last :data:`..fsutil.FOLDER_LOCK_TIMEOUT` seconds, so the job says so instead of sitting silent).

    Why the whole folder rather than just the installed id's files: 'Install to game' runs
    ``ff9mapkit build ... --preserve-existing``, which REWRITES the folder's DictionaryPatch wholesale
    (plus BattlePatch/TextPatch and the mod-global CSVs) alongside the built id's StreamingAssets bytes --
    the write-set spans registration files rebuilt from scratch, so a reliable per-id derivation isn't
    available at this layer. Per the chair's ruling (correctness beats economy) we copy the whole folder.

    The copy is taken under :func:`..fsutil.locked_mod_folder` (a concurrent deploy cannot tear it) into
    ``backups_dir/<tag>/<name>.partial`` and renamed to ``<name>`` only once COMPLETE; the revert script is
    written (atomically) only after that, so a copy that fails part-way -- or is killed by Stop -- arms
    nothing. A failed copy's own partial dir is removed (it holds no byte the untouched live folder does
    not); no earlier snapshot is ever deleted (pruning them is the owner's call). When the folder did NOT
    exist before the install, nothing is copied and the revert removes the folder the install creates."""
    import contextlib
    from .. import fsutil
    mod = Path(mod_folder)
    backups_dir, reverts_dir = Path(backups_dir), Path(reverts_dir)
    snap = partial = None
    lock = contextlib.ExitStack()
    try:                                                      # a free lock is taken at once, silently
        lock.enter_context(fsutil.locked_mod_folder(mod, timeout=0))
    except fsutil.FileLockTimeout:
        if on_wait is not None:
            on_wait()
        lock.enter_context(fsutil.locked_mod_folder(mod, timeout=fsutil.FOLDER_LOCK_TIMEOUT))
    with lock:
        tag = _install_snapshot_tag(_stamp(), backups_dir, reverts_dir, mod.name)
        try:
            if mod.is_dir():
                snap = backups_dir / tag / mod.name
                partial = snap.with_name(mod.name + ".partial")
                partial.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(mod, partial)                 # the pre-install truth, kept whole
                os.rename(partial, snap)                      # complete -> only now does it carry the name
                partial = None
            reverts_dir.mkdir(parents=True, exist_ok=True)
            script = reverts_dir / f"{INSTALL_REVERT_PREFIX}{tag}.py"
            fsutil.atomic_write_text(script, _install_revert_text(
                mod, snap, kit=_kit_root(), fallback_kit=backups_dir.parent / "ff9mapkit"))
        except BaseException:
            if partial is not None:                           # OUR torn copy only, never an earlier snapshot
                shutil.rmtree(partial, ignore_errors=True)
            elif snap is not None and snap.is_dir():          # complete but unarmed: the live folder is unchanged
                shutil.rmtree(snap, ignore_errors=True)
            raise
    return snap, script


def list_installed_folder(mod_folder, script, backups_dir) -> list:
    """After an install: switch its folder on in the game's mod list (:mod:`..modlist`), add the way back to the install's
    undo ``script``, and return what there is to say, a line each. Nothing when the folder was on already."""
    from .. import fsutil, modlist
    mod, script = Path(mod_folder), Path(script)
    listed = modlist.switch_on(mod.parent, [mod.name], backups_dir=backups_dir, stamp=_stamp())
    unlist = modlist.undo_code(modlist.record(listed, mod.parent), mod.parent, backups_dir)
    if unlist:
        fsutil.atomic_write_text(script, script.read_text(encoding="utf-8") + unlist)
    return [*modlist.told(listed), modlist.RESTART] if listed.changes else modlist.by_hand(listed)


def snapshot_mod_folder(mod_folder, backups_dir, reverts_dir):
    """:func:`install_snapshot` that never raises: the revert-script :class:`Path`, or ``None`` when the
    backup could not be written."""
    try:
        return install_snapshot(mod_folder, backups_dir, reverts_dir)[1]
    except OSError:
        return None


def install_snapshot_usage(backups_dir, mod_name):
    """``(count, total_bytes)`` of the pre-install snapshots kept for ``mod_name`` under ``backups_dir``
    (``<tag>/<mod_name>/`` dirs). Install-to-game never prunes them -- deleting a backup is the owner's call
    -- so the install job reports this growth instead (a whole-folder copy per install). Best-effort: an
    unreadable entry counts as 0 bytes; never raises."""
    count = total = 0
    for s in _snapshot_dirs(backups_dir, mod_name):
        count += 1
        total += _dir_bytes(s)
    return count, total


def interrupted_install_snapshots(backups_dir, mod_name):
    """``(paths, total_bytes)`` of the INTERRUPTED pre-install copies for ``mod_name`` -- the
    ``<tag>/<mod_name>.partial`` dirs a Stop (a hard kill, so no clean-up ran) leaves mid-copy, up to a whole
    folder's size each. They are not backups of anything (the copy never completed, and no revert points at
    one); :func:`install_snapshot_usage` does not count them, so the install job names them separately rather
    than under-reporting the disk the installs have taken. Never deleted here -- that is the owner's call."""
    paths = list(_snapshot_dirs(backups_dir, mod_name + ".partial"))
    return paths, sum(_dir_bytes(p) for p in paths)


def _snapshot_dirs(backups_dir, name):
    try:
        tags = sorted(d for d in Path(backups_dir).iterdir() if _SNAP_TAG.match(d.name))
    except OSError:
        return
    for d in tags:
        if (d / name).is_dir():
            yield d / name


def _dir_bytes(root) -> int:
    total = 0
    for r, _dirs, files in os.walk(root):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return total


def _install_revert_vars(p) -> dict:
    """``{"LIVE": ..., "SNAP": ...}`` read from an install revert script's top-level literals (``ast``, never
    executed); ``{}`` when the file cannot be read or parsed."""
    import ast
    vals = {}
    try:
        for node in ast.parse(Path(p).read_text(encoding="utf-8")).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("LIVE", "SNAP")
                    and isinstance(node.value, ast.Constant)):
                vals[node.targets[0].id] = node.value.value
    except (OSError, SyntaxError, ValueError, UnicodeDecodeError):
        return {}
    return vals


def install_revert_live(p):
    """The mod folder an Install-to-game revert script restores (its ``LIVE``), or ``None`` when unreadable.
    What a confirm names, and what :func:`latest_install_revert` filters on."""
    live = _install_revert_vars(p).get("LIVE")
    return live if isinstance(live, str) else None


def _same_folder(a, b) -> bool:
    return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def upgrade_legacy_install_revert(p) -> None:
    """Re-emit a pre-stamp ``revert_install.py`` (rmtree-then-copytree, no lock, and it DELETED the live
    folder when its snapshot had gone missing) in the copy-then-swap form, same LIVE/SNAP, mtime kept so the
    newest-pick order cannot change. Best-effort: anything unrecognised is left exactly as it is.

    THE RUN PATH ONLY -- call it right before the script is run (the Build tab's Revert and the Deployed-here
    ledger's Revert selected), never from a lookup: :func:`latest_install_revert`, the ledger scan and the
    shell's ``revert_available`` predicate are read-only, and a test that builds a Build tab against a real
    checkout must not rewrite that checkout's revert cache."""
    p = Path(p)
    if p.name != _LEGACY_INSTALL_REVERT:
        return
    try:
        if "locked_mod_folder" in p.read_text(encoding="utf-8"):
            return
        vals = _install_revert_vars(p)
        if "LIVE" not in vals or "SNAP" not in vals:
            return
        live, snap = vals["LIVE"], vals["SNAP"]
        if not isinstance(live, str) or not (snap is None or isinstance(snap, str)):
            return
        st = p.stat()
        from .. import fsutil
        fsutil.atomic_write_text(p, _install_revert_text(
            live, snap, kit=_kit_root(),
            fallback_kit=(Path(snap).parents[2] / "ff9mapkit") if snap else _kit_root()))
        os.utime(p, (st.st_atime, st.st_mtime))
    except (OSError, SyntaxError, ValueError, IndexError):
        pass


def _install_revert_order(p):
    """Sort key: newest mtime first, then -- for a TIE (one clock tick, a coarse-timestamp filesystem) -- the
    snapshot tag's creation order ``(stamp, n)``, where ``<stamp>`` is n=1 and ``<stamp>-2`` .. ``-10`` follow
    numerically. The raw name sorts ``<stamp>.py`` AFTER ``<stamp>-2.py`` ('.' > '-') and ``-9`` after
    ``-10``, which picked the OLDER snapshot's undo. The legacy unstamped name sorts below every tag."""
    tag = p.name[len(INSTALL_REVERT_PREFIX):-3] if p.name.startswith(INSTALL_REVERT_PREFIX) else ""
    if _SNAP_TAG.match(tag):
        stamp, _, n = tag[:15], tag[15:16], tag[16:]
        order = (stamp, int(n) if n else 1)
    else:
        order = ("", 0)
    return (p.stat().st_mtime, order)


def latest_install_revert(reverts_dir, *, live=None):
    """The NEWEST Install-to-game revert in ``reverts_dir`` (``revert_install_<tag>.py``, or the legacy
    ``revert_install.py``), or ``None``. Only a COMPLETE snapshot ever writes one (:func:`install_snapshot`),
    so this is the newest SUCCESSFUL install's undo.

    ``live`` = the mod folder the caller means: only scripts whose ``LIVE`` is that folder count. Every
    checkout's pinned folder shares the main repo's ``tools/scroll_out``, so without it a Build tab aimed at
    ``FF9CustomMap`` resolved another checkout's ``FF9CustomMap-lab`` undo and Revert restored the wrong
    folder. ``None`` = any folder. READ-ONLY (a legacy script is upgraded only on the run path,
    :func:`upgrade_legacy_install_revert`)."""
    if reverts_dir is None:
        return None
    d = Path(reverts_dir)
    try:
        cands = [p for p in d.glob(f"{INSTALL_REVERT_PREFIX}*.py") if p.is_file()]
        legacy = d / _LEGACY_INSTALL_REVERT
        if legacy.is_file():
            cands.append(legacy)
        if live is not None:
            cands = [p for p in cands if (lv := install_revert_live(p)) is not None and _same_folder(lv, live)]
        return max(cands, key=_install_revert_order) if cands else None
    except OSError:
        return None


def install_argv(field, mod_folder, backups_dir, reverts_dir, *, mod_name="FF9CustomMap"):
    """Install-to-game as ONE job: :mod:`.installjob` snapshots ``mod_folder`` (complete, under the folder
    lock) and only then runs the same ``ff9mapkit build ... --preserve-existing`` :func:`build_argv` would --
    in the same process, so the Output panel's Stop ends both. The snapshot is the JOB's first step, never
    the UI's: it costs nothing when the shell refuses the start, and a 500 MB copy no longer blocks the UI."""
    build = build_argv(field, mod_folder, mod_name=mod_name, preserve_existing=True)
    return [sys.executable, "-m", "ff9mapkit.editor.installjob", "--mod", str(mod_folder),
            "--backups", str(backups_dir), "--reverts", str(reverts_dir), "--", *build[3:]]


# --------------------------------------------------------------------------- deploy / revert argv
# Each returns a FULL argv whose [0] is the interpreter, so a QProcess can split it into
# program=argv[0], arguments=argv[1:], and a subprocess can run it as-is.
def _tool(repo_root, *parts):
    """A path under the RUNNING checkout's ``tools/`` -- the deploy SCRIPTS. Undo artifacts do not live
    here: they resolve through :func:`scroll_out_dir` (the main repo), matching what the scripts do."""
    return str(Path(repo_root, "tools", *parts))


def revert_install_argv(repo_root, *, live=None):
    """The interpreter + the NEWEST Install-to-game revert script for the mod folder ``live`` (dev repo:
    ``tools/scroll_out/``, see :func:`latest_install_revert`), or ``None`` if no install into it has been
    snapshotted yet."""
    p = latest_install_revert(scroll_out_dir(repo_root), live=live)
    return [sys.executable, str(p)] if p else None


def revert_install_pkg_argv(*, live=None):
    """The installed-copy Install-to-game revert for ``live`` (the newest in the per-user cache), or ``None``."""
    try:
        from .. import provision
        p = latest_install_revert(provision.deploy_reverts_dir(), live=live)
    except Exception:                                  # noqa: BLE001 -- no cache -> nothing to undo
        return None
    return [sys.executable, str(p)] if p else None


def build_argv(field, out, *, mod_name="FF9CustomMap", preserve_existing=False):
    """``ff9mapkit build`` a single field.toml into ``out`` (the 'build only' target, no deploy).

    ``preserve_existing`` is for INSTALLING into a shipping mod folder that already holds other fields:
    a build writes the whole DictionaryPatch, so without it the other fields would be unregistered
    (their files would stay, and the engine would black-screen on them)."""
    a = [sys.executable, "-m", "ff9mapkit", "build", str(field), "--out", str(out),
         "--mod-name", mod_name]
    return a + ["--preserve-existing"] if preserve_existing else a


def build_campaign_argv(path, *, newgame=False):
    """``ff9mapkit build-all`` -- compile every member of a campaign into its dist/ (no deploy). ``newgame``
    also writes the New Game entry into dist/, so a zip of it carries one."""
    a = [sys.executable, "-m", "ff9mapkit", "build-all", str(path)]
    return a + ["--newgame"] if newgame else a


def pack_argv(mod_root, out_zip, *, name=None, moguri=None):
    """``ff9mapkit pack`` -- zip a built mod folder for distribution. ``name`` = the mod-folder name
    INSIDE the zip (what Memoria.ini FolderNames will call it) when the staged folder is a dist/. ``moguri`` =
    who it is for (``"both"`` writes a zip for each kind of player)."""
    a = [sys.executable, "-m", "ff9mapkit", "pack", str(mod_root), "--out", str(out_zip)]
    if name:
        a += ["--name", str(name)]
    if moguri:
        a += ["--moguri", str(moguri)]
    return a


def deploy_field_argv(repo_root, field, *, field_id=None):
    """Reversibly deploy a field.toml into a test slot (``tools/deploy_field.py``). ``field_id`` is the slot
    the Build tab LABELS: passing it (``--id``) makes the deploy land where the label says -- CLAUDE.md §3's
    "always pass --id" reaching the GUI lane. Without it the tool re-reads ``.ff9deploy.toml`` itself, else
    the SHARED 4003 sandbox, and nags on stderr."""
    a = [sys.executable, _tool(repo_root, "deploy_field.py"), str(field)]
    if field_id is not None:
        a += ["--id", str(int(field_id))]
    return a


def deploy_field_own_id_argv(repo_root, field, field_id, name, *, mod_folder=None):
    """Reversibly deploy a field at its OWN id and name: ``deploy_field.py <field> --id <id> --name <name>``.
    ``mod_folder`` = another folder than this checkout's (:func:`hub_room_target`, :func:`room_shown_from`).

    The gap this fills: the test slot is reversible but overrides the field's id, and the game install
    uses the real id but is a wholesale ``build`` with no revert script. This is both -- the field lands
    where it declares, and the deploy backs up the DictionaryPatch, merges into it (other fields keep
    their registrations) and writes a per-id ``revert_deploy_<id>.py``.

    ``--name`` is REQUIRED here: without it deploy_field sandboxes the name to ``TEST<id>``, which is
    right for a throwaway slot and wrong for a field installed under its own identity."""
    a = [sys.executable, _tool(repo_root, "deploy_field.py"), str(field), "--id", str(field_id), "--name", str(name)]
    return a + ["--mod-folder", str(mod_folder)] if mod_folder else a


def deploy_field_inplace_argv(repo_root, field, target):
    """Reversibly deploy a verbatim fork IN PLACE on its donor id (``target`` from
    :func:`field_inplace_target`): ``deploy_field.py <field> --id <donor> --name <name> --text-block <tb>``.
    The mod folder defaults from ``.ff9deploy.toml`` (the worktree's reversible test folder). Overriding
    ``--id`` to the donor + keeping its registered text block is what makes the engine load this in place of
    the real field (and keeps the Chocobo HUD, which is hardcoded on the donor id + zone 945)."""
    return [sys.executable, _tool(repo_root, "deploy_field.py"), str(field),
            "--id", str(target["donor"]), "--name", str(target["name"]),
            "--text-block", str(target["text_block"])]


def deploy_campaign_argv(repo_root, path, *, wire_newgame=False, mod_folder=None):
    """Reversibly deploy a whole campaign (``tools/deploy_campaign.py --apply``). ``mod_folder`` pins the
    install target to the campaign's DECLARED folder (``plan.mod_folder``) -- without it the tool falls back
    to ``.ff9deploy.toml``/``FF9CustomMap``, which can silently disagree with the folder the UI labels
    (the dev-path analogue of the pkg path's mod_folder pass)."""
    a = [sys.executable, _tool(repo_root, "deploy_campaign.py"), str(path), "--apply"]
    if mod_folder:
        a += ["--mod-folder", str(mod_folder)]
    if not wire_newgame:
        a.append("--no-warp")
    return a


def deploy_battle_argv(repo_root, battle, *, trigger=None):
    """Reversibly deploy a battle map (``tools/deploy_battle.py``), optionally repointing a trigger field."""
    a = [sys.executable, _tool(repo_root, "deploy_battle.py"), str(battle)]
    if trigger:
        a += ["--trigger-field", str(trigger)]
    return a


def deploy_battle_pkg_argv(battle, mod_folder, *, trigger=None):
    """The installed-copy battle deploy: ``ff9mapkit battle-deploy`` (the same package function the repo
    script shims), into ``mod_folder``; backups + the revert script go to the per-user cache."""
    a = [sys.executable, "-m", "ff9mapkit", "battle-deploy", str(battle), "--mod-folder", str(mod_folder)]
    if trigger:
        a += ["--trigger-field", str(trigger)]
    return a


def fork_command_argv(command, *, out_abs=None):
    """Turn a reference-arc playbook line (``import-chain <seed> --out <key> ...``, from
    :func:`..refarc.parse_fork_commands`) into a runnable argv: ``[python, -m, ff9mapkit, import-chain, ...]``.
    With ``out_abs`` the ``--out`` value is rewritten to that absolute path, so the fork can run from the kit
    root (the local-package shadow) yet still land the campaign folder beside the journeys.toml."""
    import shlex
    parts = shlex.split(str(command))
    if out_abs is not None and "--out" in parts:
        i = parts.index("--out")
        if i + 1 < len(parts):
            parts[i + 1] = str(out_abs)
    return [sys.executable, "-m", "ff9mapkit", *parts]


def deploy_journey_argv(repo_root, journeys, *, apply=False, newgame="none", wire_newgame=False, apply_links=False,
                        single_folder=False):
    """Deploy (or dry-run) a multi-campaign journey manifest via ``tools/deploy_journey.py``.

    Default (no flags) = a DRY-RUN that lints + prints the ordered deploy playbook (no game files touched).
    ``apply`` = the ONE-SHOT deploy (every campaign into its own stacked folder, the cross-campaign links,
    then the hub field -- one unified revert). ``newgame`` (gated under ``--apply``) chooses where New Game
    lands -- SINGLE-OWNER, replaces the current target: ``"none"`` (unchanged, reach the hub via the debug menu (~)), ``"hub"``
    (the hub selector menu, seamless), or ``"entry"`` (STRAIGHT into the opening field, no menu -- single-journey
    only; keeps the real opening FMV). ``wire_newgame=True`` is a back-compat alias for ``newgame="hub"``.
    ``apply_links`` = re-apply ONLY the cross-campaign link ``.eb`` remaps (run after a campaign re-deploy).
    ``single_folder`` = MERGE the whole journey into ONE stacked mod folder instead of
    one folder per campaign. The dry run takes it and ``newgame`` too: it prints the steps of THAT deploy, and refuses
    what it would refuse."""
    mode = newgame if (newgame and newgame != "none") else "none"
    a = [sys.executable, _tool(repo_root, "deploy_journey.py"), str(journeys)]
    if apply_links and not apply:
        return [*a, "--apply-links"]
    if apply:
        a.append("--apply")
    if single_folder:
        a.append("--single-folder")
    if mode != "none":
        a += ["--newgame", mode]
    elif wire_newgame:                        # back-compat alias (deploy_journey maps --wire-newgame -> hub)
        a.append("--wire-newgame")
    return a


# ---- installed-copy deploy (no repo tools/): the package CLI + a per-user revert cache ----
# An installed wheel ships no tools/, so the Workspace routes campaign/journey deploys through the package
# CLI commands (ff9mapkit deploy-campaign / deploy-journey) instead of the tool scripts. Their snapshots +
# revert scripts land in provision.deploy_reverts_dir() (a per-user cache), which the Revert button reads.
def deploy_campaign_pkg_argv(path, *, wire_newgame=False, mod_folder="FF9CustomMap"):
    """`ff9mapkit deploy-campaign <path> --apply` -- the installed-copy campaign deploy (no repo tools)."""
    a = [sys.executable, "-m", "ff9mapkit", "deploy-campaign", str(path), "--apply",
         "--mod-folder", str(mod_folder)]
    if not wire_newgame:
        a.append("--no-warp")
    return a


def deploy_journey_pkg_argv(path, *, apply=False, newgame="none", apply_links=False, single_folder=False):
    """`ff9mapkit deploy-journey <path> [...]` -- the installed-copy journey deploy/dry-run (no repo tools)."""
    a = [sys.executable, "-m", "ff9mapkit", "deploy-journey", str(path)]
    if apply_links and not apply:
        return [*a, "--apply-links"]
    if apply:
        a.append("--apply")
    if single_folder:
        a.append("--single-folder")
    if newgame and newgame != "none":
        a += ["--newgame", newgame]
    return a


def deploy_field_pkg_argv(field, *, field_id, mod_folder, name=None, text_block=None):
    """``ff9mapkit deploy <field> --id N --apply`` -- the installed-copy twin of :func:`deploy_field_argv` /
    :func:`deploy_field_own_id_argv` / :func:`deploy_field_inplace_argv` (the per-id deploy into a SHARED mod
    folder, ``ff9mapkit.deployfield``, the code ``tools/deploy_field.py`` is a shim over). ``--id`` is ALWAYS
    explicit, and so is ``--mod-folder``: the folder the Build tab names is the folder the deploy lands in.
    ``name`` omitted = the sandbox name (``TEST<id>``, ``TESTROOM`` at 4003) -- the test slot; pass the field's own
    name for the own-id and in-place routes. The revert lands in the per-user cache (:func:`revert_field_pkg_argv`)."""
    a = [sys.executable, "-m", "ff9mapkit", "deploy", str(field), "--id", str(int(field_id)),
         "--mod-folder", str(mod_folder), "--apply"]
    if name:
        a += ["--name", str(name)]
    if text_block is not None:
        a += ["--text-block", str(int(text_block))]
    return a


def field_reverts_dir_pkg():
    """Where the package's per-id field deploy writes ``revert_deploy_<id>.py`` -- :func:`provision.deploy_dirs`,
    asked in THIS process so the Build tab looks exactly where the ``python -m ff9mapkit deploy`` child it starts
    (the same installed package) writes. ``None`` when the cache cannot be resolved."""
    try:
        from .. import provision
        return provision.deploy_dirs()[1]
    except Exception:                                  # noqa: BLE001 -- no cache -> nothing to find or undo
        return None


def revert_field_pkg_argv(field_id):
    """The installed-copy undo of a per-id field deploy: that id's OWN ``revert_deploy_<id>.py`` (never the generic
    latest one -- see :func:`revert_field_argv`). The path is returned whether or not it exists, so the caller's
    exists-check reads "nothing to revert"; ``None`` when the cache cannot be resolved."""
    d = field_reverts_dir_pkg()
    return [sys.executable, str(d / f"revert_deploy_{int(field_id)}.py")] if d is not None else None


def _cache_revert(name):
    """The per-user-cache revert script an installed-copy deploy wrote (deploy_reverts_dir/<name>), or None."""
    try:
        from .. import provision
        p = provision.deploy_reverts_dir() / name
        return p if p.is_file() else None
    except Exception:
        return None


def revert_campaign_pkg_argv():
    p = _cache_revert("revert_campaign.py")
    return [sys.executable, str(p)] if p else None


def revert_journey_pkg_argv():
    p = _cache_revert("revert_journey.py")
    return [sys.executable, str(p)] if p else None


def newgame_from_stock_pkg_argv(field_id, *, mod_folder=None):
    """`ff9mapkit newgame <id>` -- point New Game at a deployed field (create the field-70 override from
    stock). The installed-copy equivalent of tools/wire_newgame_from_stock.py; ``mod_folder`` as there."""
    return [sys.executable, "-m", "ff9mapkit", "newgame", str(field_id),
            *(["--mod-folder", str(mod_folder)] if mod_folder else [])]


def revert_newgame_pkg_argv():
    """The most-recent installed-copy New-Game revert (from-stock or retarget) in the per-user cache, or None."""
    try:
        from .. import provision
        rv = provision.deploy_reverts_dir()
        cands = [p for p in (rv / "revert_newgame_from_stock.py", rv / "revert_newgame_retarget.py") if p.is_file()]
        if not cands:
            return None
        return [sys.executable, str(max(cands, key=lambda x: x.stat().st_mtime))]
    except Exception:
        return None


def revert_field_argv(repo_root, field_id=None):
    """Undo a field deploy. Without ``field_id`` this is the LATEST deploy (``revert_deploy.py``, whatever
    id it targeted); with one it is that id's own script (``revert_deploy_<id>.py``), which deploy_field
    writes per id -- so reverting field 4008 cannot undo someone else's later 4003 deploy instead.

    A NAMED id never falls back to the generic script: ``revert_deploy.py`` is rewritten by every deploy of
    every id from every worktree, so the fallback undid whatever room deployed last -- possibly another
    session's. With no per-id script the returned path simply does not exist, which the Build tab reads as
    "nothing to revert"."""
    scroll = scroll_out_dir(repo_root)
    if field_id is not None:
        return [sys.executable, str(scroll / f"revert_deploy_{int(field_id)}.py")]
    return [sys.executable, str(scroll / "revert_deploy.py")]


def revert_campaign_argv(repo_root):
    return [sys.executable, str(scroll_out_dir(repo_root) / "revert_campaign.py")]


def revert_journey_argv(repo_root):
    """The interpreter + the MOST RECENT journey revert script (the unified ``revert_journey.py`` from a full
    ``--apply``, or the links-only ``revert_journey_links.py`` from ``--apply-links``), or ``None`` if no
    journey deploy is undoable yet. Picking by mtime (like :func:`revert_battle_argv`) means the GUI Revert
    undoes the user's LAST journey action, never a stale earlier unified revert."""
    s = latest_journey_revert(repo_root)
    return [sys.executable, str(s)] if s else None


def newgame_from_stock_argv(repo_root, field_id, *, mod_folder=None):
    """Point New Game at a deployed field id by CREATING the field-70 override from STOCK
    (``tools/wire_newgame_from_stock.py``) -- the robust path: it extracts stock field 70, repoints its
    terminal ``Field(50)``->``Field(<id>)`` (all 7 langs, the opening FMV+fade preserved), and works even when
    NO override exists yet (a clean install, or after a fresh wholesale campaign deploy wiped it). This is the
    disc-1-proven New-Game wiring; the patch-only :func:`newgame_retarget_argv` no-ops when there's nothing to
    patch. Reversible (writes ``revert_newgame_from_stock.py``).

    ``mod_folder``: a re-wire after a wholesale deploy MUST name the folder that deploy wiped, or it restores the
    override in the WRONG folder. ``None`` leaves the choice to the tool: the folder New Game's entry is read from now
    (:func:`ff9mapkit.newgame.entry_folder`). Mirrors :func:`newgame_from_stock_pkg_argv`."""
    return [sys.executable, _tool(repo_root, "wire_newgame_from_stock.py"), str(field_id),
            *(["--mod-folder", str(mod_folder)] if mod_folder else [])]


def newgame_retarget_argv(repo_root, field_id):
    """Point New Game straight at a deployed field id by PATCHING an existing field-70 override
    (``tools/retarget_newgame_warp.py``). NO-OPS when no override exists -- prefer
    :func:`newgame_from_stock_argv` (create-from-stock) for a fresh fork. Reversible."""
    return [sys.executable, _tool(repo_root, "retarget_newgame_warp.py"), str(field_id)]


def latest_newgame_revert(repo_root):
    """The most-recent New-Game revert script -- the create-from-stock ``revert_newgame_from_stock.py`` OR the
    patch ``revert_newgame_retarget.py`` -- by mtime (like :func:`latest_journey_revert`), or ``None``. So the
    GUI Revert undoes whichever New-Game action ran LAST, regardless of which wiring tool wrote it."""
    scroll = scroll_out_dir(repo_root)
    cands = [p for p in (scroll / "revert_newgame_from_stock.py", scroll / "revert_newgame_retarget.py")
             if p.is_file()]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def revert_newgame_argv(repo_root):
    """The interpreter + the most-recent New-Game revert script (from-stock or retarget), or ``None``."""
    s = latest_newgame_revert(repo_root)
    return [sys.executable, str(s)] if s else None


def revert_battle_argv(repo_root):
    """The interpreter + the latest ``revert_battle_*.py``, or ``None`` if no battle deploy to undo."""
    s = latest_battle_revert(repo_root)
    return [sys.executable, str(s)] if s else None


def revert_battle_pkg_argv():
    """The newest installed-copy ``revert_battle_*.py`` in the per-user cache, or ``None``."""
    try:
        from .. import provision
        scripts = sorted(provision.deploy_reverts_dir().glob("revert_battle_*.py"),
                         key=lambda p: p.stat().st_mtime, reverse=True)
    except Exception:                                  # noqa: BLE001 -- no cache -> nothing to undo
        return None
    return [sys.executable, str(scripts[0])] if scripts else None


def coop_setup_argv(action, code=None, *, lan=None, new_code=False, rebuild_room=False,
                    guest_slots=None, guest_wait=None, ghost_as=None, follow_host=None):
    """``ff9mapkit coop host|join`` argv, setup only (``--no-bridge`` -- the GUI runs the bridge
    in-process). ``lan``: None = relay mode; ``""`` = bare ``--lan`` (host); an IP = ``--lan <ip>`` (join).
    The play-style knobs (s37) pass through when not None: ``guest_slots`` a human slot spec
    ('none'/'2'/'2,3'), ``guest_wait`` seconds, ``ghost_as`` off/auto/name, ``follow_host`` a bool.
    (The ``--diorama`` knob was removed with the s42 engine -- the diorama is always-on.)"""
    a = [sys.executable, "-m", "ff9mapkit", "coop", str(action)]
    if code:
        a.append(str(code))
    a.append("--no-bridge")
    if lan is not None:
        a += ["--lan"] if lan == "" else ["--lan", str(lan)]
    if new_code:
        a.append("--new-code")
    if rebuild_room:
        a.append("--rebuild-room")
    if guest_slots is not None:
        a += ["--guest-slots", str(guest_slots)]
    if guest_wait is not None:
        a += ["--guest-wait", str(int(guest_wait))]
    if ghost_as is not None:
        a += ["--ghost-as", str(ghost_as)]
    if follow_host is not None:
        a += ["--follow-host", "on" if follow_host else "off"]
    return a
