"""A campaign's own battles: the ``[[battle]]`` rows of campaign.toml, and the battles that its rooms start.

A row names a ``battle.toml`` (docs/BATTLE_DESIGN.md). The campaign's build puts that battle into the mod of its rooms, so
one deploy installs both, one undo takes both out, and one zip holds both. A battle that a room starts and that nothing in
the game registers breaks off with an error while it loads, so the checks name every one that the project does not make.

A battle.toml is written by its author and belongs in a repository. The battle's map and the scene that it was forked from
come from the game and do not. Where the two are kept apart, the row's ``files`` name the folder of the second.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import campaign as _campaign
from . import catalog, idsites
from .battle.build import BattleProject, validate_battle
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
    def lacking(self) -> str:
        """Which of the files that the build needs are not there, in a sentence with what makes them. ``""`` = none."""
        lack = self.project.missing if self.project else []
        if not lack:
            return ""
        shown = ", ".join(lack[:2]) + (f" and {len(lack) - 2} more" if len(lack) > 2 else "")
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
    BattleProject)]``, ``rooms`` = ``[(id, name)]``."""
    out, at, room_at = [], {}, dict(rooms)
    for label, p in battles:
        if p.scene_id is not None and p.scene_id in room_at:
            out.append(f"battle {label} and room {room_at[p.scene_id]} have the same number ({p.scene_id}). The game keeps "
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


def problems(plan, folder, rooms: dict, *, joined=None) -> tuple:
    """``(errors, warnings)`` for :func:`ff9mapkit.campaign.lint_campaign`. ``rooms`` = ``{name of a room: its tables}``;
    ``joined`` = the journey, whose other campaigns bring their battles too."""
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
    errors += clashes([(b.label, b.project) for b in own if b.project], [(m.new_id, m.name) for m in plan.rows])

    have = {b.number for b in own}
    for other in (joined.plans.values() if joined else ()):
        have |= set(numbers(other))
    makers = None
    for n, said in unmade(rooms, have).items():
        makers = _makers(folder) if makers is None else makers
        who = ", ".join(f"{room} ({where})" for room, where in said[:3]) + (f" and {len(said) - 3} more" if len(said) > 3 else "")
        warnings.append(f"battle {n} is started by {who}, but neither the game nor this campaign has it, and a battle that "
                        f"nothing in the game has breaks off with an error while it loads. "
                        + (f"{makers[n]} makes it: give it a [[battle]] row in campaign.toml, with toml = "
                           f"{fmt(makers[n])}." if n in makers else
                           "If you made it, give it a [[battle]] row in campaign.toml, with the path of its battle.toml.")
                        + " Then it is installed and packed with the rooms.")
    return errors, warnings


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
