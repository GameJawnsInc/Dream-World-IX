"""A boat of your own as the overworld editor drives it: the ONE place the editor's ``world-boat`` commands are built,
what the card reads each time it opens, and the ghost (the boat's spot and the square it boards from).

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run``, Place runs it without, Remove runs
:func:`remove_command`; each reads the verdict ``--report-json`` writes.

NOT A DRAFT. A boat is world SCRIPTS (the dispatchers of every world state it sails in, in every language) and a line
of the name table, which the game reads whole from one folder -- a draft carries world meshes only. So Place writes
the folder itself, after a confirmation, and its undo is ``world-boat --remove``, which puts every script back byte
for byte. A folder holds ONE boat (the engine steers one ship): placing it again moves it.

THE WATER is judged by the verb against the world as the game has it (the live folder): an island still in the draft
is not land a boat can put the party ashore on until it is promoted.
"""
from __future__ import annotations

import math

import numpy as np

from .forestedit import CENTRE_STEP, SoupIndex, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)
from .landmarkedit import folder_arg                                     # noqa: F401  (the same folder naming)

DONOR = "boat"
SPOKES = 16
HULL_R = 8.0                       # the ghost's hull disc (world units): the boat's spot, not its size
HULL_LIFT = 0.6                    # ...stood this far above the water it marks: level with the sea plane it z-fought
                                   # it away (gui_snap world:3d-boat, the first render: no disc at all)
BOAT_PIN_H = 16.0                  # the marker of the boat a folder holds: a refusal mark's 7u read as a speck


def command(folder, at, *, name: str, when=None, model=None, dry_run: bool = True, report=None) -> list:
    """The ``world-boat`` argv (after ``python -m ff9mapkit``) that places (or moves) the folder's boat at ``at``.
    ``when`` (a story flag) and ``model`` (its hull; None keeps the boat's own) are said only when there is one."""
    argv = ["world-boat", "--mod-folder", str(folder),
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}",
            "--name", " ".join(str(name).split())]
    if when is not None:
        argv += ["--when", str(int(when))]
    if model is not None:
        argv += ["--model", str(int(model))]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def remove_command(folder, *, dry_run: bool = False, report=None) -> list:
    """The ``world-boat --remove`` argv: the folder's boat out of every script it was written into."""
    argv = ["world-boat", "--mod-folder", str(folder), "--remove"]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def facts(source, game) -> dict:
    """What the card reads, on a worker, each time it opens: ``{"boat": row or None, "hulls": [...]}`` -- the folder's
    boat as its scripts hold it (``boat.deployed``: its point, name, nameplate case, story flag, world states and hull)
    and the hulls it can wear (``boat.hulls``: the Narciss, then each minted world model a folder the game loads
    registers, with what is wrong with one it cannot)."""
    from . import boat as B
    return {"boat": B.deployed(folder_arg(source, game), game=game), "hulls": B.hulls(game=game)}


def hull_label(h) -> str:
    """A hull as the card's list says it: the Narciss by its name, a minted one by its GEO name and id."""
    from . import boat as B
    if int(h["id"]) == B.HULL:
        return "Blue Narciss (the game's)"
    return f"{h['name']} ({h['id']})"


def ghost(at, ground_y: float = 0.0):
    """``(tris, rim)``: a small disc just above the water at the boat's spot (``HULL_LIFT``), and the square the party
    boards it from as the rim, on the water (the boat's own reach test: within ``boat.BOARD_REACH`` on both axes)."""
    from . import boat as B
    x, z = float(at[0]), float(at[1])
    y = float(ground_y)
    a = np.linspace(0.0, 2.0 * math.pi, SPOKES, endpoint=False)
    disc = np.column_stack([x + HULL_R * np.cos(a), np.full(SPOKES, y + HULL_LIFT), z + HULL_R * np.sin(a)])
    c = np.array([x, y + HULL_LIFT, z])
    tris = np.array([[c, disc[k], disc[(k + 1) % SPOKES]] for k in range(SPOKES)], dtype=np.float64)
    r = float(B.BOARD_REACH)
    corners = [(x - r, z + r), (x + r, z + r), (x + r, z - r), (x - r, z - r)]
    rim = []
    for k in range(4):                                   # each side walked, so the rim's band follows the square
        (ax, az), (bx, bz) = corners[k], corners[(k + 1) % 4]
        for t in np.linspace(0.0, 1.0, 8, endpoint=False):
            rim.append((ax + (bx - ax) * t, y, az + (bz - az) * t))
    return tris, np.asarray(rim, dtype=np.float64)


def empty_soup() -> SoupIndex:
    """The card's ground: none. The boat floats at sea level, the verb judges the water and the land near it from the
    world as the game has it, and a folder with no land of its own has no soup to read."""
    return SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                      "blocks": []})


def same_spot(a, b) -> bool:
    """Two points the command spells the same (the card's click against the boat the folder holds)."""
    if a is None or b is None:
        return False
    return all(fmt_num(p, CENTRE_STEP) == fmt_num(q, CENTRE_STEP) for p, q in zip(a, b))
