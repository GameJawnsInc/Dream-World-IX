r"""WHERE THE HEADLESS CENSUSES LIVE -- one place, read by every tier-w gate that reads one.

Two generations sit side by side under `C:\gd\SCRATCH\summon-format\headless`:

* :data:`NEW` (the ``-skip-channel`` folders): made with the request an SFXRework cast carries
  (``headless/sfx_host.REQ_SKIP_CHANNEL``, 2026-11-28).  A frame number in it is the cast's frame number.
  Every census of this generation was run :data:`ROLLS` times, once per ROLL of the effect programs'
  random generator (``sfx_host.roll_seed``): roll 0 is a fresh process, the folder with no suffix, and
  roll N is ``...-rollN``.  The draw census goes further where it is known to be open: every container
  with a row some of those rolls lacks was run under :data:`DEEP_ROLLS` (``deep_rolls.py``), so its
  folders ``-roll4`` and up hold those containers only.
* :data:`OLD`: made while the host still sent ``flgs = 0``, so every program ran its own caster channel
  first -- a particle burst on frames 5-44 no in-game cast draws, and on an effect that waits on the
  channel every later frame 19 to 21 late.  One roll.  Kept, never overwritten, and read only by
  ``recensus_diff.py``.

:data:`CURRENT` is the generation the kit's tables are built from, which is the one the gates read.
``regen_census_tables.py`` writes the kit's tables from it; ``RECENSUS.md`` is the record of the move
from one generation to the other.

WHY SEVERAL ROLLS.  An effect draws its random numbers from one generator, and which CLUT a particle is
drawn through -- on a few pages, whether the page is read at all -- is a roll.  A census of one run holds
one roll's reads, and a fresh process always rolls low first (from state 0 the generator's first value is
0).  So a table is the UNION over the rolls: a row is in it if any roll read it, with the counts of the
first roll that did (roll 0's wherever roll 0 has it, so a frame figure is still one a first-of-launch
cast can be held to) and a mask of the rolls that saw it.  More rolls would find more one-frame reads;
the mask says how many rows rest on a single roll.  Only a census of THIS generation is ever folded in:
an old-request census carries the channel's burst.

WHO CASTS.  Every census ran each container as a PLAYER's cast (``--caster player``).  An effect an enemy
casts runs on another timeline, about 9 frames sooner on most containers and with the same cells
(``headless/README.md``, *Who casts is an input*); the corpus does not say which effects are whose, so no
table built from these claims an enemy's frame numbers.
"""
from __future__ import annotations

import os
from typing import Dict, List

CORPUS = r"C:\gd\SCRATCH\summon-format"
_H = os.path.join(CORPUS, "headless")

#: the rolls of the dice EVERY container of the fixed-request generation was censused under
ROLLS = 4
#: ...and the rolls the draw census ran a container under once any of its rows differed between those
DEEP_ROLLS = 16


def _rolls(path: str, n: int = ROLLS) -> List[str]:
    return [path + ("-roll%d" % r if r else "") for r in range(n)]


#: ``PRIMS``  ``sfx_host.py census`` -- prims, sampled cells, executed blit destinations (one roll: the
#:            blit destinations are the same cells under every seed, ``seed_probe.py corpus``)
#: ``ROUTES`` ``raster.py routes`` -- where every texture key reads from, every copy; ``control.json`` beside it
#: ``FEEDS``  ``raster.py routes --only <the 66 target containers>`` -- the same run again: the target's feeds
#: ``SCREEN`` ``raster.py routes --draw`` -- THE DRAW CENSUS: every frame drawn, every read charged to its upload
#: ``STALE``  ``stale_census.py`` -- THE REFRESH CENSUS: is each copy ever seen
NEW: Dict[str, List[str]] = {
    "PRIMS": [os.path.join(_H, "census-skip-channel", "census.json")],
    "ROUTES": _rolls(os.path.join(_H, "raster", "routes-skip-channel")),
    "FEEDS": _rolls(os.path.join(_H, "raster", "feeds-skip-channel")),
    "SCREEN": _rolls(os.path.join(_H, "raster", "screen-skip-channel"), DEEP_ROLLS),
    "STALE": _rolls(os.path.join(_H, "raster", "stale-skip-channel")),
}
#: the same five as the old host wrote them (the program's own channel run first), one roll each
OLD: Dict[str, List[str]] = {
    "PRIMS": [os.path.join(_H, "census.json")],
    "ROUTES": [os.path.join(_H, "raster", "routes")],
    "FEEDS": [os.path.join(_H, "raster", "feeds")],
    "SCREEN": [os.path.join(_H, "raster", "screen")],
    "STALE": [os.path.join(_H, "raster", "stale")],
}

#: the generation the kit's tables are built from -- what every gate reads
CURRENT = NEW

#: each kind's folders, roll 0 first
PRIMS, ROUTES, FEEDS, SCREEN, STALE = (CURRENT[k] for k in ("PRIMS", "ROUTES", "FEEDS", "SCREEN", "STALE"))


def mask_rolls(mask: int) -> List[int]:
    """The rolls a row's mask names, lowest first."""
    return [r for r in range(32) if mask >> r & 1]


def union(per_roll, n: int, mask: bool = True, key=None) -> list:
    """THE UNION OVER THE ROLLS.  ``per_roll[i]`` is roll i's rows, keyed by their first ``n`` columns: a
    row of the union is the FIRST roll's that has the key (so roll 0's counts wherever roll 0 has it),
    followed -- with ``mask`` -- by the bit mask of the rolls that have it.  Rows come back sorted by
    their key columns, or by ``key(key columns)`` where a table has its own order."""
    out: Dict[tuple, list] = {}
    for i, rows in enumerate(per_roll):
        for r in rows:
            e = out.get(tuple(r[:n]))
            if e is None:
                out[tuple(r[:n])] = [tuple(r[n:]), 1 << i]
            else:
                e[1] |= 1 << i
    return [k + v + ((m,) if mask else ()) for k, (v, m) in
            sorted(out.items(), key=(lambda kv: key(kv[0])) if key else None)]


def unsteady(per_roll, n: int) -> list:
    """The keys (first ``n`` columns) that some roll has and another lacks, each with the mask of the rolls
    that have it -- empty where a table's rows do not depend on the dice."""
    full = (1 << len(per_roll)) - 1
    return [r[:n] + (r[-1],) for r in union(per_roll, n) if r[-1] != full]
