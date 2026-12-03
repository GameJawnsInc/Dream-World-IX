"""Reshaping the ground as the overworld editor drives it: raise, lower or level the land under a disc, the ONE
place the editor's ``world-terrain`` command is built, the ghost, and the one law that is exact before any read.

``world-terrain`` is the kit's oldest shaping verb and the only one that works on ANY land -- stock continents as
well as kit islands -- because it only ever moves the ground's own vertices (RESHAPE, never OVERLAY). Its gates are
the verb's: the stitch pins hold every weld to water, beach, river and Object; the walk gate refuses an edge the edit
turns unclimbable; the entrance guard refuses a dropped entrance tile. None of them can be known without reading the
blocks, so the card's preview runs only :func:`preview` (the edit must stay on the map and off the world's seam, where
the verb does not wrap), and ``world-terrain --dry-run`` judges the rest.

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run`` and Accept without, and both read the verdict
``--report-json`` writes.

A HANDLE, NOT A BRUSH. One edit is one stamped disc with a centre, a radius, an amount and a falloff: a recipe row
that replays. The editor never paints (the form lesson: authored surface is where the defects land).

LEVEL TO A HEIGHT. A flatten always names its target (``--height``): the card offers the height of the ground you
clicked. Left to itself the verb takes the mean under the disc, which a re-run on changed ground would move.

THE GHOST is the stamp, not the result: the disc's rim on the clicked ground and the dome (or dish, or level plate)
the falloff draws over a FLAT lawn. The real edit follows the ground it finds and holds its seams; Check says what it
moved.

THE DRAFT'S DISC-4 HALF: the verb's disc-4 step is a replay on disc 4's own ground wherever the discs differ, run by
the mirror, and a draft cannot mirror. So Accept makes the replay's own call (:func:`commands`), as the sink and the
coast cards do.
"""
from __future__ import annotations

import math

import numpy as np

from .forestedit import CENTRE_STEP, SoupIndex, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)
from .sinkedit import is_draft                                         # noqa: F401

DONOR = "terrain"                  # the card's one "donor": a reshape carries nothing
OPS = ("raise", "lower", "flatten")
FALLOFFS = ("smooth", "gauss", "cone")
RADIUS_RANGE = (4.0, 48.0)         # the radius handle's stops (a 48u disc already spans four blocks)
AMOUNT_RANGE = (0.5, 8.0)          # raise / lower, in units: the walk gate judges every value
LEVEL_RANGE = (-2.0, 45.0)         # a flatten's target height (stock land runs from the shore to 42.68)
DEFAULTS = {"radius": 12.0, "amount": 2.0, "falloff": "smooth"}
RINGS, SPOKES = 8, 40              # the ghost's grid


def weight(t, falloff: str = "smooth"):
    """The verb's own falloff (``mesh._falloff``), vectorised: 1 at the centre, 0 at the rim."""
    t = np.clip(np.asarray(t, dtype=np.float64), 0.0, 1.0)
    if falloff == "cone":
        return 1.0 - t
    if falloff == "gauss":
        k = 2.5
        g0 = math.exp(-k * k)
        return (np.exp(-(k * t) ** 2) - g0) / (1.0 - g0)
    return 1.0 - t * t * (3.0 - 2.0 * t)


def blocks(at, radius: float) -> list:
    """The blocks a reshape at ``at`` reads and may write: the rect its disc's box covers (``reshape``'s own range),
    UNCLIPPED -- a block off the 24x20 grid is the seam the verb does not cross."""
    x, z = float(at[0]), float(at[1])
    bx0, bx1 = math.floor((x - radius) / 64.0), math.floor((x + radius) / 64.0)
    by0, by1 = math.floor(-(z + radius) / 64.0), math.floor(-(z - radius) / 64.0)
    return [(bx, by) for by in range(by0, by1 + 1) for bx in range(bx0, bx1 + 1)]


def preview(at, radius: float) -> dict:
    """The one law that needs no read: ``{"ok", "why", "where", "blocks"}``. The disc must lie on the map, clear of
    the seam -- ``world-terrain`` does not wrap, so an edit across x = 0/1536 (or the top and bottom rows) would stop
    at the edge and leave a step there."""
    bl = blocks(at, radius)
    off = [(bx, by) for bx, by in bl if not (0 <= bx < 24 and 0 <= by < 20)]
    if off:
        x, z = float(at[0]), float(at[1])
        edge = [(min(max(x, 0.0), 1536.0), z)] if any(not 0 <= bx < 24 for bx, _by in off) else \
            [(x, min(max(z, -1280.0), 0.0))]
        return {"ok": False, "why": "the disc crosses the edge of the map, and a reshape does not carry across the "
                                    "world's seam (it would stop there and leave a step)",
                "where": edge, "blocks": [b for b in bl if b not in off]}
    return {"ok": True, "why": "", "where": [], "blocks": bl}


def ghost(at, *, op: str, radius: float, amount: float = 2.0, falloff: str = "smooth", ground_y: float = 0.0,
          height=None):
    """``(tris, rim)``: the stamp over a flat lawn at ``ground_y`` -- a dome (raise), a dish (lower) or a level plate
    at ``height`` (flatten) -- and the disc's rim on the ground."""
    cx, cz = float(at[0]), float(at[1])
    a = np.linspace(0.0, 2.0 * math.pi, SPOKES, endpoint=False)
    rim = np.column_stack([cx + radius * np.cos(a), np.full(SPOKES, float(ground_y)), cz + radius * np.sin(a)])
    t = np.linspace(0.0, 1.0, RINGS + 1)
    w = weight(t, falloff)
    if op == "flatten":
        target = float(ground_y if height is None else height)
        ys = ground_y + (target - ground_y) * w
    else:
        ys = ground_y + (abs(amount) if op == "raise" else -abs(amount)) * w
    ring = [np.column_stack([cx + radius * tk * np.cos(a), np.full(SPOKES, yk), cz + radius * tk * np.sin(a)])
            for tk, yk in zip(t, ys)]
    tris = []
    for k in range(RINGS):
        inner, outer = ring[k], ring[k + 1]
        for s in range(SPOKES):
            s2 = (s + 1) % SPOKES
            if k:
                tris.append((inner[s], outer[s], inner[s2]))
            tris.append((inner[s2] if k else inner[0], outer[s], outer[s2]))
    return np.asarray(tris, dtype=np.float64), rim


def command(mod_folder, at, *, op: str, radius: float = 12.0, amount: float = 2.0, height=None,
            falloff: str = "smooth", disc: int = 1, skip_mirror: bool = False, dry_run: bool = True,
            report=None, when=None) -> list:
    """The ``world-terrain`` argv (after ``python -m ff9mapkit``): the centre on the editor's grid, the radius and
    the amount always given (they are the edit), the falloff only off its default. A flatten names its height.
    ``when`` (the story card, rung C28) makes it a story stamp: ``--form 2 --when <condition>``, the ground the
    cells it reaches switch to once the condition holds."""
    if op not in OPS:
        raise ValueError(f"a reshape raises, lowers or flattens, not {op!r}")
    argv = ["world-terrain", "--mod-folder", str(mod_folder),
            "--at", f"{fmt_num(at[0], CENTRE_STEP)},{fmt_num(at[1], CENTRE_STEP)}",
            "--radius", fmt_num(radius, 0.5)]
    if op == "flatten":
        if height is None:
            raise ValueError("a flatten names the height it levels to")
        argv += ["--flatten", "--height", fmt_num(height, 0.1)]
    else:
        argv += [f"--{op}", fmt_num(abs(amount), 0.1)]
    if falloff != DEFAULTS["falloff"]:
        argv += ["--falloff", falloff]
    if when is not None:
        from .forms import check_condition
        argv += ["--form", "2", "--when", check_condition(when)]
    if disc != 1:
        argv += ["--disc", str(int(disc))]
    if skip_mirror:
        argv.append("--skip-mirror")
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


def commands(mod_folder, at, *, report=None, report4=None, **kw) -> list:
    """Accept's two calls into a draft: the disc-1 reshape, then the same reshape on disc 4's own ground
    (``--skip-mirror``), the call ``world-terrain``'s replay makes (module docstring)."""
    return [command(mod_folder, at, dry_run=False, report=report, **kw),
            command(mod_folder, at, disc=4, skip_mirror=True, dry_run=False, report=report4, **kw)]
