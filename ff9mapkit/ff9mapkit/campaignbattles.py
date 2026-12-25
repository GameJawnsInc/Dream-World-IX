"""A campaign's own battles: the ``[[battle]]`` rows of campaign.toml, and the battles that its rooms start.

A row names a ``battle.toml`` (docs/BATTLE_DESIGN.md). The campaign's build puts that battle into the mod of its rooms, so
one deploy installs both, one undo takes both out, and one zip holds both. A battle that a room starts and that nothing in
the game registers breaks off with an error while it loads, so the checks name every one that the project does not make.

A battle.toml is written by its author and belongs in a repository. The battle's map and the scene that it was forked from
come from the game and do not. Where the two are kept apart, the row's ``files`` name the folder of the second.
"""
from __future__ import annotations

import contextlib
import hashlib
import itertools
import shutil
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

from . import campaign as _campaign
from . import catalog, idsites
from .battle.build import BattleProject, validate_battle
from .campaign import CampaignError
from .tomltext import fmt

#: What reading a battle.toml that somebody typed can raise.
_BATTLE_ERRORS = (OSError, ValueError, TypeError, AttributeError, KeyError)


@dataclass
class Listed:
    """One ``[[battle]]`` row and what is behind it."""
    row: "_campaign.Battle"
    path: Path                                       # its battle.toml
    project: "BattleProject | None" = None           # None = it can't be read
    wrong: str = ""                                  # why

    @property
    def label(self) -> str:
        """What a message calls it."""
        return self.row.toml_rel

    @property
    def number(self) -> "int | None":
        """The number under which the game will know it. None for one that only changes a battle of the game."""
        n = self.project.scene_id if self.project else None
        return n if isinstance(n, int) and not isinstance(n, bool) else None

    @property
    def name(self) -> str:
        """The name of its scene, or that of the map it changes."""
        return self.project.label if self.project else self.path.parent.name

    @property
    def gone(self) -> str:
        """The files that the build needs and that are not there, the first two by name. ``""`` = none."""
        lack = self.project.missing if self.project else []
        return ", ".join(lack[:2]) + (f" and {len(lack) - 2} more" if len(lack) > 2 else "")

    @property
    def fetchable(self) -> bool:
        """Whether some of those are made from the game (:func:`fetch`)."""
        return self.project is not None and any(self.project.source_of(f) for f in self.project.missing)

    @property
    def lacking(self) -> str:
        """Which of the files that the build needs are not there, in a sentence with what makes them. ``""`` = none."""
        if not (shown := self.gone):
            return ""
        lack = self.project.missing
        where = f" in {self.row.files}" if self.row.files else ""
        made = [f for f in lack if self.project.source_of(f)]
        cure = ["Run `ff9mapkit fetch-assets <campaign.toml>` to make them from your own install."
                if len(made) == len(lack) else
                "`ff9mapkit fetch-assets <campaign.toml>` makes the files in scene/ from your own install, and the map is "
                "yours to make." if made else
                "`ff9mapkit battle-import` makes them from your own install."]
        if not self.row.files:
            cure.append('If they are in another folder, name it in the row of campaign.toml: files = "...".')
        return f"the build needs files that are not there{where}: {shown}. {' '.join(cure)}"


def listed(plan, folder=None) -> list:
    """Every :class:`Listed` battle of a campaign, as its file lists them. Never raises."""
    if not plan.battles:                               # a plan that no file holds yet has no folder either
        return []
    folder, out = Path(folder if folder is not None else plan.root), []
    for row in plan.battles:
        path = folder / row.toml_rel
        away = next((p for p in (row.toml_rel, row.files)
                     if p and not (_campaign._rel_is_clean(p) or _campaign._within(folder, folder / p))), None)
        if away:
            out.append(Listed(row, path, wrong=f"{away} is outside of the campaign's folder. Copy it into the campaign."))
        elif not path.is_file():
            out.append(Listed(row, path, wrong="there is no such file. Correct the row in campaign.toml, or take it out."))
        else:
            try:
                project = BattleProject.load(path, folder / row.files if row.files else path.parent)
                if not isinstance(project.raw.get("battlemap"), dict):
                    raise ValueError("it has no [battlemap] table")
                out.append(Listed(row, path, project))
            except _BATTLE_ERRORS as e:
                out.append(Listed(row, path, wrong=f"it can't be read ({e})."))
    return out


def numbers(plan, folder=None) -> dict:
    """``{number: name}`` of the battles that a campaign brings."""
    return {b.number: b.name for b in listed(plan, folder) if b.number is not None}


def own_numbers(plan, folder=None) -> set:
    """The numbers that no room of the campaign may get: those of its battles, and of battles in its folder that it does not
    list yet."""
    folder = folder if folder is not None else plan.root
    return set() if folder is None else {*numbers(plan, folder), *_makers(Path(folder))}


def campaign_of(battle_toml) -> "tuple | None":
    """``(plan, folder, row)`` of the campaign that lists the battle in this file, None for a battle of no campaign. A copy
    of the file in the row's ``files`` folder is that battle too."""
    here = Path(battle_toml).resolve()
    for folder in list(here.parents)[:5]:
        if not (folder / "campaign.toml").is_file():
            continue
        try:
            plan = _campaign.load_campaign(folder / "campaign.toml")
        except _BATTLE_ERRORS:                             # its own check says what is wrong with it
            continue
        for row in plan.battles:
            if here in ((folder / row.toml_rel).resolve(), (folder / row.files / here.name).resolve() if row.files else None):
                return plan, folder, row
    return None


def files_of(battle_toml) -> "Path | None":
    """The folder with the map and the scene files of the battle in this file, where its campaign names one."""
    _plan, folder, row = campaign_of(battle_toml) or (None, None, None)
    return folder / row.files if row is not None and row.files else None


def _same_map(a: BattleProject, b: BattleProject) -> bool:
    """Whether two battles that make the same map make it alike. True too where a file is missing: that is said elsewhere."""
    def read(p):
        return {f.name.lower(): f.read_bytes() for f in p.map_files}
    try:
        return read(a) == read(b)
    except OSError:
        return True


def clashes(battles, rooms) -> list:
    """What is wrong between the battles, and between them and the rooms, of ONE mod. ``battles`` = ``[(what to call it,
    BattleProject)]``, ``rooms`` = ``[(id, what to call it)]``."""
    out, at, room_at = [], {}, dict(rooms)
    for label, p in battles:
        if p.scene_id is not None and p.scene_id in room_at:
            out.append(f"battle {label} and {room_at[p.scene_id]} have the same number ({p.scene_id}). The game keeps "
                       f"the scripts of rooms and of battles in one list, so one of the two would run the other's. Give the "
                       f"battle another scene_id.")
        for what, key, so in (
                ("scene_id", p.scene_id, "and a room that starts it gets only one of the two"),
                ("scene_name", str(p.scene_name).upper() if p.scene_name else None,
                 "and the game finds a battle's files by it"),
                ("repoint_scene", p.bm.get("repoint_scene"), "so both change the map of the same battle")):
            if key is None:
                continue
            other = at.setdefault((what, key), label)
            if other != label:
                out.append(f"battles {other} and {label} both say {what} = {fmt(p.bm[what])}, {so}. Change one of them.")
        other, theirs = at.setdefault(("bbg", p.bm.get("bbg")), (label, p))
        if other != label and p.bm.get("bbg") and not _same_map(theirs, p):
            out.append(f"battles {other} and {label} both make the map {p.bbg}, and make it differently, so one of them would "
                       f"be fought on the other's. Give one a map of its own ([battlemap] bbg and fbx, and the name of the "
                       f"fbx file).")
    return out


def shared(plans: dict, hub=None) -> list:
    """:func:`clashes` between the campaigns that go into one game (``plans`` = ``{folder: CampaignPlan}``), and with the
    hub's room (``(id, what to call it)``): the numbers and names of battles are one list for all of its mods. What is wrong
    inside of one campaign is left to its own check."""
    battles = {f: [(f"{f}/{b.label}", b.project) for b in listed(plan) if b.project] for f, plan in plans.items()}
    if not any(battles.values()):
        return []
    rooms = {f: [(m.new_id, f"room {f}/{m.name}") for m in plan.rows] for f, plan in plans.items()}
    inside = {said for f in plans for said in clashes(battles[f], rooms[f])}
    every = [r for of in rooms.values() for r in of] + ([hub] if hub else [])
    return [said for said in clashes([b for of in battles.values() for b in of], every) if said not in inside]


def _makers(folder: Path) -> dict:
    """``{number: battle.toml}`` for the battles whose files are in a campaign's folder, listed or not."""
    from .tomlcache import load_toml
    out = {}
    for p in (*sorted(folder.glob("*/battle.toml")), *sorted(folder.glob("*/*/battle.toml"))):
        try:
            n = load_toml(p)["battlemap"]["scene_id"]
        except _BATTLE_ERRORS:
            continue
        if isinstance(n, int):
            out.setdefault(n, p.relative_to(folder).as_posix())
    return out


def unmade(rooms: dict, have) -> dict:
    """``{number: [(room, where)]}`` of the battles that rooms start and that neither the game nor ``have`` has. ``rooms`` =
    ``{name of a room: its tables}``."""
    out: dict = {}
    for room, raw in rooms.items():
        for b in idsites.battles(raw):
            if b.starts and b.scene not in have and catalog.scene_name(b.scene) is None:
                said = out.setdefault(b.scene, [])
                if room not in [r for r, _w in said]:
                    said.append((room, b.where))
    return out


BREAKS = "a battle that nothing in the game has breaks off with an error while it loads"


def not_brought(plan, folder, rooms: dict, *, joined=None, game=None) -> list:
    """What is said of the battles that ``rooms`` (as in :func:`unmade`) of a campaign start and that nothing brings into
    the game with them. ``joined`` = the journey, whose other campaigns bring theirs too; ``game`` = the author's install,
    where a battle that was deployed by itself may be: then it works there, and only there."""
    have = set(numbers(plan, folder))
    for other in (joined.plans.values() if joined else ()):
        have |= set(numbers(other))
    if not (missing := unmade(rooms, have)):
        return []
    from .deploystack import battles_in
    out, makers, there = [], _makers(Path(folder)), battles_in(game) if game is not None else {}
    for n, said in missing.items():
        who = ", ".join(f"{room} ({where})" for room, where in said[:3]) + (f" and {len(said) - 3} more" if len(said) > 3 else "")
        out.append(f"battle {n} is started by {who}, but "
                   + (f"this campaign does not bring it. Your game has it in {there[n]}. Somebody who installs the campaign "
                      f"does not, and {BREAKS}. " if there.get(n) not in (None, plan.mod_folder) else
                      f"neither the original game nor this campaign has it, and {BREAKS}. ")
                   + (f"{makers[n]} makes it: give it a [[battle]] row in campaign.toml, with toml = {fmt(makers[n])}."
                      if n in makers else
                      "If you made it, give it a [[battle]] row in campaign.toml, with the path of its battle.toml.")
                   + " Then it is installed and packed with the rooms.")
    return out


def notes_of_room(project) -> list:
    """The same for the check of ONE room that is loaded by itself (:class:`ff9mapkit.build.FieldProject`). A room of no
    campaign can't bring a battle: there it is only a reminder. ``[]`` for a room that starts none of its own."""
    mine = {project.name: project.raw}
    if not unmade(mine, ()):
        return []
    if (of := project.member) is not None:
        return not_brought(of.plan, of.folder, mine, joined=of.joined)
    from .journey import battles_beside_hub
    return [f"{where}: battle {n} is not one of the original game's. Deploy its battle.toml too (`ff9mapkit "
            f"battle-deploy`): {BREAKS}. (advisory)"
            for n, ((_room, where), *_more) in unmade(mine, battles_beside_hub(project.toml_path)).items()]


def problems(plan, folder, rooms: dict, *, joined=None, game=None) -> tuple:
    """``(errors, warnings)`` for :func:`ff9mapkit.campaign.lint_campaign`. ``rooms`` = ``{name of a room: its tables}``;
    ``joined`` and ``game`` as in :func:`not_brought`."""
    folder, errors, warnings = Path(folder), [], []
    own, seen = listed(plan, folder), set()
    for b in own:
        if (at := b.path.resolve()) in seen:
            errors.append(f"battle {b.label} is listed twice in campaign.toml. One row is enough.")
            continue
        seen.add(at)
        if b.wrong:
            errors.append(f"battle {b.label}: {b.wrong}")
            continue
        try:
            errors += [f"battle {b.label}: {p}" for p in validate_battle(b.project, files=False)]
        except Exception as e:                           # noqa: BLE001 -- the build would stop on it: say so, go on checking
            errors.append(f"battle {b.label}: the build could not read it ({type(e).__name__}: {e})")
        if b.lacking:
            warnings.append(f"battle {b.label}: {b.lacking}")
    errors += clashes([(b.label, b.project) for b in own if b.project], [(m.new_id, f"room {m.name}") for m in plan.rows])
    return errors, warnings + not_brought(plan, folder, rooms, joined=joined, game=game)


def for_build(plan, folder, *, leave_out: bool = False) -> tuple:
    """``(projects, warnings)``: the battles that the build of a campaign puts into its mod. Raises
    :class:`~ff9mapkit.campaign.CampaignError` for one whose files are not there; with ``leave_out`` the mod is built
    without it."""
    projects, warnings = [], []
    for b in listed(plan, folder):
        if b.wrong or b.lacking:
            if b.wrong or not leave_out:
                raise _campaign.CampaignError(f"battle {b.label}: {b.wrong or b.lacking}")
            warnings.append(f"battle {b.label} is not in this build: {b.lacking}")
            continue
        projects.append(b.project)
    return projects, warnings


def started_by(plan, folder, number) -> list:
    """The names of the campaign's rooms that start the battle with this number."""
    return [] if number is None else sorted({m.name for _i, m, raw in _campaign._member_tomls(plan, folder)
                                             for b in idsites.battles(raw) if b.starts and b.scene == number})


# ---------------------------------------------------------------- the files that come from the game
def alone(battle_toml) -> Listed:
    """The battle in one file, listed or not."""
    path = Path(battle_toml)
    _plan, _folder, row = campaign_of(path) or (None, None, None)
    return Listed(row or _campaign.Battle(path.name), path, BattleProject.load(path))


def fetch(battles, *, game=None, force: bool = False) -> tuple:
    """Make the files of ``battles`` (:class:`Listed`) that come from the game, from the install of whoever runs this.
    ``force`` = those that are there too. Returns ``({label: [file, ...]}, [what is not there after that, and why])``."""
    from .battle.extract import fetch_files
    written, left = {}, []
    for b in battles:
        if b.wrong:
            left.append(f"battle {b.label}: {b.wrong}")
            continue
        try:
            if (force or b.project.missing) and (made := fetch_files(b.project, game=game, force=force)):
                written[b.label] = made
        except (RuntimeError, ValueError, OSError) as e:
            left.append(f"battle {b.label}: {e}")
            continue
        lack = b.project.missing
        if b.project.fbx_rel in lack:
            left.append(f"battle {b.label}: its map {b.project.fbx_rel} is not there. A map that you made or changed is yours "
                        f"to put back. If it is one of the game's as it is, say which under [battlemap] in battle.toml, for "
                        f'example source_map = "BBG_B013".')
        if any(f != b.project.fbx_rel for f in lack):
            left.append(f"battle {b.label}: the files in scene/ are not there, and battle.toml does not say which battle of "
                        f'the game it was forked from. Say it under [battlemap], for example source_scene = "EF_R007".')
    return written, left


# ---------------------------------------------------------------- a new battle, and one that goes
def free_number(plan, folder, *, game=None) -> int:
    """The number of a new battle: the first free one in the second half of the campaign's block of ids, so that its rooms
    can go on counting up in the first."""
    from . import pack
    rooms, half = {m.new_id for m in plan.rows}, plan.id_base + pack.BLOCK_SIZE // 2
    taken = rooms | own_numbers(plan, folder) | _campaign.ids_beside(folder, game=game)
    for n in (*range(half, plan.id_base + pack.BLOCK_SIZE), *range(max(rooms, default=half) + 1, pack.FIELD_ID_MAX + 1)):
        if n not in taken:
            with contextlib.suppress(ValueError):            # one that the engine keeps for itself
                return pack.check_custom_id(n)
    raise CampaignError(f"there is no free number left for a battle from {half} on")


def suggest_name(plan, folder) -> str:
    """A name for the campaign's next battle: what its rooms' names begin with (:func:`ff9mapkit.campaign.suggest_room_name`),
    and a number (``CAVE_BATTLE1``)."""
    folder = Path(folder)
    tag = _campaign.suggest_room_name(plan, folder).rpartition("_ROOM")[0]
    taken = {b.name.upper() for b in listed(plan, folder)} | {p.name.upper() for p in folder.iterdir()}
    return next(name for n in itertools.count(1) if (name := f"{tag}_BATTLE{n}") not in taken)


def free_map(plan, folder, name: str, *, game=None) -> str:
    """The name of a new map, ``BBG_B<number>``, for the battle ``name``. The game finds a map by its name in all of its
    mods, so two authors should not both begin with the first number that the original game leaves free: the names of the
    campaign and of the battle say where to begin."""
    from .battle.build import _REAL_BBG_MAX
    from .config import ModLayout
    from .tomlcache import load_toml
    taken = set()
    for at in (Path(folder), *(p.root for _f, p in _campaign.sibling_campaigns(folder))):
        for p in (*at.glob("*/battle.toml"), *at.glob("*/*/battle.toml")):
            with contextlib.suppress(*_BATTLE_ERRORS):
                taken.add(str(load_toml(p)["battlemap"]["bbg"]).upper())
    if game is not None:
        with contextlib.suppress(OSError):
            taken |= {m.name.upper() for mod in Path(game).iterdir() if (at := ModLayout(mod).battlemap_all_dir).is_dir()
                      for m in at.iterdir()}
    first, count = _REAL_BBG_MAX + 1, 999 - _REAL_BBG_MAX
    begin = int.from_bytes(hashlib.sha1(f"{plan.name}/{name}".encode()).digest()[:4], "big")
    for k in range(count):
        if (bbg := f"BBG_B{first + (begin + k) % count}") not in taken:
            return bbg
    raise CampaignError(f"there is no free number left for a battle map from BBG_B{first} to BBG_B999")


def _row_edit(folder: Path, toml_rel: str, files: str = "") -> tuple:
    """The change to campaign.toml that lists one more battle, as :class:`ff9mapkit.rearrange.Change` takes it."""
    from .fileformat import CURRENT, KEY, raise_line
    from .rearrange import _edit
    row = {"toml": toml_rel, **({"files": files} if files else {})}

    def change(raw: dict) -> None:
        raw.setdefault("battle", []).append(row)
        raw[KEY] = CURRENT["campaign"]                       # an older kit would build the campaign without its battles

    def prepare(doc) -> None:
        last = {t: max((i.nth for i in doc.items if i.head and i.path == (t,)), default=None) for t in ("battle", "field")}
        table = next((t for t, n in last.items() if n is not None), "campaign")
        doc.insert_table(doc.own_end((table,), nth=last.get(table) or 0),
                         [*([] if table == "battle" else [_campaign._BATTLES_SAY]), "[[battle]]", f"toml = {fmt(toml_rel)}",
                          *([f"files = {fmt(files)}   {_campaign._FILES_SAY}"] if files else [])])
        raise_line(doc, tomllib.loads(doc.text), "campaign")
    return _edit(folder / "campaign.toml", change, prepare)


def _free_folder(folder: Path, name: str) -> Path:
    """``<folder>/<name>``, where nothing is yet."""
    dest = folder / _campaign.validate_folder_name(name)
    if dest.exists():
        raise CampaignError(f"{dest} is there already. Nothing was written: give the battle another name.")
    return dest


def _new_folder(folder: Path, name: str, fill, edit: tuple) -> None:
    """Let ``fill`` write into a folder that becomes ``<folder>/<name>``, and list the battle in it: both, or nothing."""
    from .rearrange import Change
    dest = _free_folder(folder, name)
    try:
        with tempfile.TemporaryDirectory(prefix=".ff9mk-battle-", dir=folder) as td:
            fill(Path(td) / name)
            Change(edits=[edit], moves=[(Path(td) / name, dest)]).apply()
    except CampaignError:
        raise
    except (RuntimeError, ValueError, OSError) as e:         # no game, no such file in it, no room on the disk
        raise CampaignError(str(e)) from None


def _refuse_clash(plan, folder, label: str, project: BattleProject) -> None:
    """Raise when a battle can't be in one mod with the campaign's rooms and its other battles."""
    own = [(b.label, b.project) for b in listed(plan, folder) if b.project]
    rooms = [(m.new_id, f"room {m.name}") for m in plan.rows]
    before = clashes(own, rooms)
    if new := [said for said in clashes([*own, (label, project)], rooms) if said not in before]:
        raise CampaignError(" ".join(new))


def add(plan, folder, battle, *, files=None) -> Listed:
    """List a battle that its author has made already (``battle`` = its battle.toml, or the folder of that). One from outside
    of the campaign's folder is copied in. ``files`` = the folder with its map and scene files, where that is another one.
    Raises :class:`~ff9mapkit.campaign.CampaignError`; then nothing was written."""
    from .rearrange import Change
    folder, src = Path(folder), Path(battle)
    src = src / "battle.toml" if src.is_dir() else src
    base, home = folder.resolve(), src.resolve().parent
    inside = _campaign._within(base, home, base_resolved=True)
    try:
        project = BattleProject.load(src, files)
        if not isinstance(project.raw.get("battlemap"), dict):
            raise ValueError("it has no [battlemap] table")
    except FileNotFoundError:
        raise CampaignError(f"{src}: there is no such file.") from None
    except _BATTLE_ERRORS as e:
        raise CampaignError(f"{src}: it can't be read as a battle.toml ({e}).") from None
    if any(b.path.resolve() == src.resolve() for b in listed(plan, folder)):
        raise CampaignError(f"The campaign lists {src.resolve().relative_to(base).as_posix()} already.")
    if files is not None and not (inside and _campaign._within(base, files, base_resolved=True)):
        raise CampaignError("A battle and the folder with its files should both be in the campaign's folder. Copy them there "
                            "first.")
    own = str(project.scene_name or home.name)               # the name of its folder, once it is copied in
    label = src.resolve().relative_to(base).as_posix() if inside else f"{own}/{src.name}"
    _refuse_clash(plan, folder, label, project)
    away = "" if files is None or Path(files).resolve() == home else Path(files).resolve().relative_to(base).as_posix()
    edit = _row_edit(folder, label, away)
    if inside:
        Change(edits=[edit]).apply()
    else:
        if _campaign._within(home, base, base_resolved=True):
            raise CampaignError(f"The campaign is inside of {home.name}, the battle's folder, so that can't be copied into "
                                f"it. Give the battle a folder of its own.")
        if more := next((p for p in home.rglob("*.toml") if p.resolve() != src.resolve() and (
                p.name in ("battle.toml", "campaign.toml", "journeys.toml") or p.name.endswith(".field.toml"))), None):
            raise CampaignError(f"{home.name} has more in it than this battle ({more.relative_to(home).as_posix()}), and the "
                                f"whole folder would be copied. Give the battle a folder of its own.")
        _new_folder(folder, own, lambda at: shutil.copytree(home, at), edit)
    plan.battles.append(row := _campaign.Battle(label, away))
    return next(b for b in listed(plan, folder) if b.row is row)


def planned(plan, folder, donor, name: str, *, bbg=None, ship_as=None, number=None, game=None) -> BattleProject:
    """The battle that :func:`make` makes, without its files: all that can be refused before the game is read is refused
    here, with a :class:`~ff9mapkit.campaign.CampaignError`."""
    from .battle import cardart
    folder, scene = Path(folder), cardart.scene_of(donor)
    if scene is None:
        raise CampaignError(f"{donor} is not one of the game's battles. `ff9mapkit battle-list --scenes` lists them.")
    bbg = str(bbg or cardart.scene_background(scene)).upper()
    number = free_number(plan, folder, game=game) if number is None else number
    ship_as = str(ship_as or free_map(plan, folder, name, game=game)).upper()
    said = BattleProject({"battlemap": {"bbg": ship_as, "scene_id": number, "scene_name": name, "source_map": bbg,
                                        "source_scene": scene}}, folder / name)
    if wrong := validate_battle(said, files=False):
        raise CampaignError(" ".join(wrong))
    _refuse_clash(plan, folder, name, said)
    _free_folder(folder, name)
    return said


def make(plan, folder, donor, name: str, *, bbg=None, ship_as=None, number=None, game=None) -> Listed:
    """Make a battle of the campaign's own out of one of the game's (``donor``, a name such as ``EF_R007`` or its number),
    in ``<folder>/<name>/``, and list it. ``bbg`` = another map of the game than that battle has; ``ship_as`` = what the
    copy of the map is called (:func:`free_map`), so that a change to it leaves the game's own battles alone; ``number`` =
    :func:`free_number`. Raises :class:`~ff9mapkit.campaign.CampaignError`; then nothing was written."""
    from .battle import extract
    folder = Path(folder)
    said = planned(plan, folder, donor, name, bbg=bbg, ship_as=ship_as, number=number, game=game).bm
    _new_folder(folder, name, lambda at: extract.write_battle_project(
        said["source_map"], at, name=name, scene_id=said["scene_id"], game=game, fork_scene=said["source_scene"],
        ship_as=said["bbg"]), _row_edit(folder, f"{name}/battle.toml"))
    plan.battles.append(row := _campaign.Battle(f"{name}/battle.toml"))
    return next(b for b in listed(plan, folder) if b.row is row)


def take_out(campaign_toml, label: str):
    """Take the battle that campaign.toml calls ``label`` out of its campaign: a :class:`ff9mapkit.rearrange.Change`. Its
    files stay. Its row goes, for no save knows a battle by its place."""
    from .rearrange import Change, _edit
    campaign_toml = Path(campaign_toml)
    plan, folder = _campaign.load_campaign(campaign_toml), campaign_toml.parent
    k = next((i for i, b in enumerate(plan.battles) if b.toml_rel == label), None)
    if k is None:
        raise CampaignError(f"The campaign lists no battle {label}.")

    def change(raw: dict) -> None:
        del raw["battle"][k]
        if not raw["battle"]:
            del raw["battle"]

    def prepare(doc) -> None:
        rows = [i for i in doc.items if i.head and i.path == ("battle",)]
        for_all = len(rows) > 1 and doc.lines[rows[k].start - 1].strip() == _campaign._BATTLES_SAY
        doc.gone |= doc.lines_about("battle", nth=k, above=not for_all)
        below = max(doc.gone) + 1
        while for_all and not doc.lines[below].strip():      # the line that speaks of them all stands above the next one
            doc.gone.add(below)
            below += 1
    by = started_by(plan, folder, listed(plan, folder)[k].number)
    return Change(edits=[_edit(campaign_toml, change, prepare)], says=[
        f"Its files stay in {Path(label).parent.as_posix()}/.",
        "The next deploy of the campaign takes it out of the game too.",
        *([f"{', '.join(by[:3])}{f' and {len(by) - 3} more rooms' if len(by) > 3 else ''} still start{'s'[:len(by) == 1]} "
           f"it, and {BREAKS}. Take it out there too."] if by else [])])
