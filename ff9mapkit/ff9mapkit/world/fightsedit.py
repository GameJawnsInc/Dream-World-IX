"""The fights on your land as the overworld editor drives them: the ONE place the editor's ``world-fights`` commands
are built, what the card reads once when it opens, and the ghost (the land's cells).

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run``, Set runs it without, Take out runs
:func:`remove_command`; each reads the verdict ``--report-json`` writes.

NOT A DRAFT. A set of fights is one line of the folder's ``StreamingAssets/Data/World/Encounters.txt`` (engine patch
s176), which the game reads at every world load from the folders it loads -- not from a draft. So Set writes the
folder itself, after a confirmation, and Take out removes exactly that line. The land is the folder's own ground as
the game has it (the live folder): land still in the draft gets fights once it is promoted.
"""
from __future__ import annotations

import numpy as np

from .forestedit import CENTRE_STEP, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)
from .landmarkedit import folder_arg                           # noqa: F401  (the same folder naming)

DONOR = "fights"
#: How often, as the card offers it: (label, ``world-fights --rate``), the verb's default first
RATE_CHOICES = (("As often as usual", "normal"), ("Half as often", "rarely"), ("Half again as often", "often"),
                ("Twice as often", "very-often"))


def command(folder, at, *, fight: str, rate: str = "normal", dry_run: bool = True, report=None,
            disc: int = 1) -> list:
    """The ``world-fights`` argv (after ``python -m ff9mapkit``) that sets the fights on the land at ``at``. ``fight``
    is ``"like:<area>"`` (a region's own fights on the land's ground) or ``"scene:<id>[,<id>...]"`` (battles of your
    own pick). ``rate`` is said only when it is not the verb's default."""
    kind, _, value = str(fight).partition(":")
    argv = ["world-fights", "--mod-folder", str(folder),
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}"]
    if kind == "like":
        argv += ["--like", value]
    elif kind == "scene":
        argv += ["--scenes", value]
    else:
        raise ValueError(f"a fight is like:<area> or scene:<id>, not {fight!r}")
    if rate and rate != "normal":
        argv += ["--rate", str(rate)]
    if int(disc) != 1:
        argv += ["--disc", str(int(disc))]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def remove_command(folder, at, *, dry_run: bool = False, report=None, disc: int = 1) -> list:
    """The ``world-fights --remove`` argv for the set whose land holds ``at``."""
    argv = ["world-fights", "--mod-folder", str(folder), "--remove",
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}"]
    if int(disc) != 1:
        argv += ["--disc", str(int(disc))]
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def facts(source, game, *, disc: int = 1) -> dict:
    """What the card reads, on a worker, each time it opens: the folder's walkable ground by cell (``grounds``), the
    game's own fights by region and ground (``stock``), the battles a pick may name (``scenes``), the sets the folder
    already holds (``sets``) and every scene's monsters in words (``who``)."""
    from . import fights as F
    folder = folder_arg(source, game)
    stock = F.stock_sets(game)
    scenes = F.scene_choices(game)
    who = {r["scene"]: r["monsters"] for r in scenes}
    for s in stock:
        for sc in s["scenes"]:
            who.setdefault(sc, F.monsters(sc, game))
        if s["friendly"]:
            who.setdefault(s["friendly"], F.monsters(s["friendly"], game))
    return {"folder": folder, "grounds": F.ground_cells(folder, disc=disc, game=game), "stock": stock,
            "scenes": scenes, "sets": F.sets(folder, game), "who": who, "disc": disc}


def land_at(facts_, at):
    """``(land, None)`` for the land under ``at`` (from the read ground, no disc access), or ``(None, why)``."""
    from . import fights as F
    try:
        return F.land(facts_["folder"], at, grounds=facts_.get("grounds") or {}), None
    except F.FightsRefused as e:
        return None, str(e)


def here(facts_, at):
    """``(name, set)`` of the set whose land holds ``at`` in the world the card edits, or None."""
    from . import fights as F
    cell = F.cell_of(float(at[0]), float(at[1]))
    world = "blank" if int(facts_.get("disc", 1)) == 9 else "main"
    for name, s in (facts_.get("sets") or {}).items():
        if not s["clear"] and s["world"] == world and cell in s["cells"]:
            return name, s
    return None


def options(facts_, the_land) -> list:
    """The Fights list for a land: ``[(label, value)]`` -- each region's own fights on the land's ground (``like:``),
    then each battle a pick may name (``scene:``)."""
    who = facts_.get("who") or {}
    out = []
    ground = the_land["ground"] if the_land else None
    for s in facts_.get("stock") or ():
        if s["topograph"] != ground:
            continue
        names = "; ".join(dict.fromkeys(who.get(sc, f"scene {sc}") for sc in s["scenes"]))
        out.append((f"Like {s['place']}: {names}", f"like:{s['areas'][0]}"))
    for r in facts_.get("scenes") or ():
        out.append((f"Only {r['monsters']} ({r['where']}, scene {r['scene']})", f"scene:{r['scene']}"))
    return out


def value_for(facts_, the_land, held) -> str | None:
    """The option that says back a set the land already holds: its region's when the scenes are a stock record's on
    the land's ground, its one battle when it has one, else None."""
    if not held:
        return None
    scenes = list(held["scenes"])
    for s in facts_.get("stock") or ():
        if the_land and s["topograph"] == the_land["ground"] and list(s["scenes"]) == scenes:
            return f"like:{s['areas'][0]}"
    if len(set(scenes)) == 1:
        return f"scene:{scenes[0]}"
    return None


def ghost(cells, ground_y: float = 0.0):
    """``(tris, rim)``: each cell of the land as a square on the ground, and the land's outer edge as the rim -- one
    closed ring (the view stands a band on consecutive points): the cells' outside edges chained into loops, the
    longest kept (a land's outline; a lake inside it would be a second loop)."""
    from .fights import CELL
    y = float(ground_y)
    tris, nxt = [], {}
    have = set(map(tuple, cells))
    for cx, cz in sorted(have):
        x0, z0 = cx * CELL, -cz * CELL
        x1, z1 = x0 + CELL, z0 - CELL
        a, b, c, d = (x0, z0), (x1, z0), (x1, z1), (x0, z1)
        tris += [[(a[0], y, a[1]), (b[0], y, b[1]), (c[0], y, c[1])], [(a[0], y, a[1]), (c[0], y, c[1]), (d[0], y, d[1])]]
        for n, (p_, q) in (((cx, cz - 1), (a, b)), ((cx + 1, cz), (b, c)), ((cx, cz + 1), (c, d)), ((cx - 1, cz), (d, a))):
            if n not in have:                            # an outside edge, each cell's walked the same way round
                nxt.setdefault(p_, []).append(q)
    loops = []
    while nxt:
        first = next(iter(nxt))
        loop, at = [first], first
        while True:
            ends = nxt.get(at)
            if not ends:
                break
            to = ends.pop()
            if not ends:
                del nxt[at]
            if to == first:
                break
            loop.append(to)
            at = to
        loops.append(loop)
    ring = max(loops, key=len) if loops else []
    rim = []
    for k, (px, pz) in enumerate(ring):
        qx, qz = ring[(k + 1) % len(ring)]
        for t in np.linspace(0.0, 1.0, 4, endpoint=False):
            rim.append((px + (qx - px) * t, y, pz + (qz - pz) * t))
    return np.asarray(tris, dtype=np.float64).reshape(-1, 3, 3), np.asarray(rim, dtype=np.float64).reshape(-1, 3)
