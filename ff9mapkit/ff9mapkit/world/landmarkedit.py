"""An enterable place as the overworld editor drives it: the ONE place the editor's ``world-landmark`` commands are
built, the ghost, and what the card reads once when it opens.

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run``, Place runs it without, Remove runs
:func:`remove_command`; each reads the verdict ``--report-json`` writes.

NOT A DRAFT. Every other card writes into a draft the game does not load. A landmark cannot: a draft carries world
meshes only, and an entrance is mostly world SCRIPTS (the dispatchers, in every language) and a line of the name
table, which the game reads whole from one folder. So Place writes the folder itself, after a confirmation, and its
undo is ``world-landmark --remove``, which takes back exactly what was written. The card refuses to place while a
draft holds edits of its own: promoting that draft later would write its older copy of the block over the entrance's
trigger tiles.

THE GHOST is what the verb decides before it reads anything (``landmark.trigger_for``): the 32u cell the point
falls in, and the disc of trigger tiles inside it.
"""
from __future__ import annotations

import math

import numpy as np

from .forestedit import CENTRE_STEP, SoupIndex, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)

DONOR = "landmark"
SPOKES = 32


def folder_arg(source, game) -> str:
    """How the command names the folder: by NAME when it is one of the install's (so the verb knows it for the
    stack's own folder), else its path."""
    from pathlib import Path
    src = Path(str(source))
    try:
        if game is not None and src.parent.resolve() == Path(str(game)).resolve():
            return src.name
    except OSError:
        pass
    return str(src)


def command(folder, at, enters, *, name=None, building=None, dry_run: bool = True, report=None, disc: int = 1,
            map_dot: str = "visited") -> list:
    """The ``world-landmark`` argv (after ``python -m ff9mapkit``) that places a landmark. ``disc=9``: in the folder's
    blank world, its way out (rung C32). ``map_dot`` (a named place's dot on the world map, rung C39) is said only when
    it is not the verb's own default, "visited"."""
    argv = ["world-landmark", "--mod-folder", str(folder),
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}", "--enters", str(int(enters))]
    if int(disc) != 1:
        argv += ["--disc", str(int(disc))]
    if name and str(name).strip():
        argv += ["--name", " ".join(str(name).split())]
    if building:
        argv += ["--building", str(building)]
    if map_dot and map_dot != "visited" and name and str(name).strip():
        argv += ["--map-dot", str(map_dot)]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def remove_command(folder, at, *, keep_building: bool = False, dry_run: bool = False, report=None,
                   disc: int = 1) -> list:
    """The ``world-landmark --remove`` argv for the landmark in the cell holding ``at`` (``disc=9``: in the folder's
    blank world)."""
    argv = ["world-landmark", "--mod-folder", str(folder), "--remove",
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}"]
    if int(disc) != 1:
        argv += ["--disc", str(int(disc))]
    if keep_building:
        argv.append("--keep-building")
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def ghost(at, ground_y: float = 0.0):
    """``(tris, rim)``: the trigger disc (``landmark.trigger_for``) as a fan on the ground, and the cell's square
    as the rim -- the two things the verb fixes from the point alone."""
    from . import landmark as LM
    (tx, tz), radius, _moved = LM.trigger_for(at)
    a = np.linspace(0.0, 2.0 * math.pi, SPOKES, endpoint=False)
    disc = np.column_stack([tx + radius * np.cos(a), np.full(SPOKES, float(ground_y)), tz + radius * np.sin(a)])
    c = np.array([tx, float(ground_y), tz])
    tris = np.array([[c, disc[k], disc[(k + 1) % SPOKES]] for k in range(SPOKES)], dtype=np.float64)
    cx, cz = LM.cell_for(at)
    x0, z1 = cx * LM.CELL, -cz * LM.CELL
    corners = [(x0, z1), (x0 + LM.CELL, z1), (x0 + LM.CELL, z1 - LM.CELL), (x0, z1 - LM.CELL)]
    rim = []
    for k in range(4):                                   # each side walked, so the rim's band follows the square
        (ax, az), (bx, bz) = corners[k], corners[(k + 1) % 4]
        for t in np.linspace(0.0, 1.0, 8, endpoint=False):
            rim.append((ax + (bx - ax) * t, float(ground_y), az + (bz - az) * t))
    return tris, np.asarray(rim, dtype=np.float64)


def facts(source, game, *, disc: int = 1) -> dict:
    """What the card reads, on a worker, each time it opens: ``{"fields": {id: folder}, "placed": [rows]}`` -- the
    custom fields the game's folders register (what a landmark may enter) and the landmarks this folder holds in
    the world the card edits (``disc``: 1 the game's own, 9 the folder's blank world)."""
    from . import landmark as LM
    folder = folder_arg(source, game)
    return {"fields": LM.registered_fields(game), "placed": LM.deployed(folder, game=game, disc=disc)}


def here(placed, at):
    """The landmark already standing in the cell that holds ``at``, or None."""
    from . import landmark as LM
    cell = LM.cell_for(at)
    for row in placed or ():
        if tuple(row["cell"]) == cell:
            return row
    return None
