"""The story card's building and entrance (editor rung C29): the ONE place the editor's ``world-forms --building2 /
--entrance2 --when`` command is built, the block a click picks, the one law that needs no read, and the ghost.

A story building and a story entrance are a BLOCK's: the engine switches a whole block to its form-2 ground (engine
patch s92), so a click names the block it lands in. ``--building2 X Y none`` removes the block's stock building once
the condition holds (its hole filled from the ground round it); ``--building2 X Y PATH.obj --at WX WZ`` shows that
building there instead (s93; render only, the ground under it blocked); ``--entrance2 X Y off`` closes the block's
entrance then, ``only`` opens it only then. With ``--when`` the verb arms the block (its ``Form.txt``) in the same
call, on discs 1 and 4, once everything has planned.

THE CLI STAYS THE ORACLE: whether the block has a building to remove, a hole the kit can fill or an entrance to switch
needs the block read, so Check runs the command with ``--dry-run`` and reads the verdict ``--report-json`` writes. The
preview judges only the static law: the block is on the map and is not one of stock's 26 story blocks.
"""
from __future__ import annotations

import math

import numpy as np

from .forestedit import fmt_num

CHANGES = ("ground", "building", "entrance")
BUILDINGS = ("none", "obj")                      # the card's two: removed, or another building (an OBJ)
ENTRANCES = ("off", "only")                      # the card's two: closes then, or opens only then
INSET = 1.0                                      # the ghost plate stops this far inside the block's edge


def cell_of(at) -> tuple:
    """The block ``(bx, by)`` world point ``at`` lies in (columns folded onto the grid)."""
    x, z = float(at[0]), float(at[1])
    return int(math.floor(x / 64.0)) % 24, int(math.floor(-z / 64.0))


def block_centre(cell) -> tuple:
    return 64.0 * cell[0] + 32.0, -(64.0 * cell[1] + 32.0)


def preview(at) -> dict:
    """The law that needs no read: ``{"ok", "why", "where", "blocks"}``. The block must be on the map and must not be
    one of the 26 blocks stock switches with its own places (they change on the game's own conditions)."""
    from .forms import SWITCHABLE
    bx, by = cell_of(at)
    if not 0 <= by < 20:
        return {"ok": False, "why": "the point is off the map", "where": [tuple(at)], "blocks": []}
    if (bx, by) in SWITCHABLE:
        return {"ok": False, "where": [block_centre((bx, by))], "blocks": [(bx, by)],
                "why": f"block ({bx},{by}) already changes with {SWITCHABLE[(bx, by)]} on the game's own condition"}
    return {"ok": True, "why": "", "where": [], "blocks": [(bx, by)]}


def ghost(cell, ground_y: float = 0.0):
    """``(tris, rim)``: a flat plate over the block (``INSET`` inside its edge) at ``ground_y``, and its outline."""
    x0, z1 = 64.0 * cell[0] + INSET, -64.0 * cell[1] - INSET
    x1, z0 = x0 + 64.0 - 2 * INSET, z1 - 64.0 + 2 * INSET
    y = float(ground_y)
    rim = np.array([(x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0)], dtype=np.float64)
    tris = np.array([(rim[0], rim[1], rim[2]), (rim[0], rim[2], rim[3])], dtype=np.float64)
    return tris, rim


def command(mod_folder, at, *, change: str, when: str, building: str = "none", obj=None, entrance: str = "off",
            dry_run: bool = True, report=None) -> list:
    """The ``world-forms`` argv (after ``python -m ff9mapkit``) for the block ``at`` lies in. ``building`` "obj" puts
    ``obj`` there, centred on ``at`` (``--at``); "none" removes the block's stock building. ``entrance`` "off" closes
    the block's entrance once ``when`` holds, "only" opens it only then."""
    from .forms import check_condition
    bx, by = cell_of(at)
    argv = ["world-forms", "--mod-folder", str(mod_folder)]
    if change == "building":
        if building == "obj":
            if not obj:
                raise ValueError("pick the building's OBJ")
            argv += ["--building2", str(bx), str(by), str(obj), "--at", fmt_num(at[0], 0.5), fmt_num(at[1], 0.5)]
        elif building == "none":
            argv += ["--building2", str(bx), str(by), "none"]
        else:
            raise ValueError(f"a story building is removed (none) or another one (obj), not {building!r}")
    elif change == "entrance":
        if entrance not in ENTRANCES:
            raise ValueError(f"a story entrance closes (off) or opens only then (only), not {entrance!r}")
        argv += ["--entrance2", str(bx), str(by), entrance]
    else:
        raise ValueError(f"world-forms makes a building or an entrance change, not {change!r}")
    argv += ["--when", check_condition(when)]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv
