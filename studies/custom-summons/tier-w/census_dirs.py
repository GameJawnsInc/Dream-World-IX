r"""WHERE THE HEADLESS CENSUSES LIVE -- one place, read by every tier-w gate that reads one.

Two generations sit side by side under `C:\gd\SCRATCH\summon-format\headless`:

* :data:`NEW` (the ``-skip-channel`` folders): made with the request an SFXRework cast carries
  (``headless/sfx_host.REQ_SKIP_CHANNEL``, 2026-11-28).  A frame number in it is the cast's frame number.
* :data:`OLD`: made while the host still sent ``flgs = 0``, so every program ran its own caster channel
  first -- a particle burst on frames 5-44 no in-game cast draws, and on an effect that waits on the
  channel every later frame 19 to 21 late.  Kept, never overwritten.

:data:`CURRENT` is the generation the kit's tables are built from, which is the one the gates read.
``recensus_diff.py`` reads both and says what moved between them; ``regen_census_tables.py`` writes the
kit's tables from :data:`CURRENT`.  Moving the kit from one generation to the other is therefore: point
:data:`CURRENT` at it, regenerate, re-pin the gates, and record every pin that moved
(``RECENSUS.md``).

Every census ran each container ONCE, as a PLAYER's cast (``--caster player``), from the random state a
fresh process starts with.  Two things follow, and no table built from these may claim otherwise:

* an effect an enemy casts runs on another timeline (``headless/README.md``, *Who casts is an input*);
  the corpus does not say which effects are whose, so the frame numbers are a player's cast;
* a read that depends on the plugin's random numbers is in a census only if that one run's dice put it
  there (``headless/seed_probe.py``; ``RECENSUS.md``, *The dice*).
"""
from __future__ import annotations

import os

CORPUS = r"C:\gd\SCRATCH\summon-format"
_H = os.path.join(CORPUS, "headless")

#: ``PRIMS``  ``sfx_host.py census`` -- prims, sampled cells, executed blit destinations
#: ``ROUTES`` ``raster.py routes`` -- where every texture key reads from, every copy; ``control.json`` beside it
#: ``FEEDS``  ``raster.py routes --only <the 66 target containers>`` -- the same run again: the target's feeds
#: ``SCREEN`` ``raster.py routes --draw`` -- THE DRAW CENSUS: every frame drawn, every read charged to its upload
#: ``STALE``  ``stale_census.py`` -- THE REFRESH CENSUS: is each copy ever seen
NEW = {
    "PRIMS": os.path.join(_H, "census-skip-channel", "census.json"),
    "ROUTES": os.path.join(_H, "raster", "routes-skip-channel"),
    "FEEDS": os.path.join(_H, "raster", "feeds-skip-channel"),
    "SCREEN": os.path.join(_H, "raster", "screen-skip-channel"),
    "STALE": os.path.join(_H, "raster", "stale-skip-channel"),
}
#: the same five as the old host wrote them (the program's own channel run first)
OLD = {
    "PRIMS": os.path.join(_H, "census.json"),
    "ROUTES": os.path.join(_H, "raster", "routes"),
    "FEEDS": os.path.join(_H, "raster", "feeds"),
    "SCREEN": os.path.join(_H, "raster", "screen"),
    "STALE": os.path.join(_H, "raster", "stale"),
}

#: the generation the kit's tables are built from -- what every gate reads
CURRENT = OLD

PRIMS, ROUTES, FEEDS, SCREEN, STALE = (CURRENT[k] for k in ("PRIMS", "ROUTES", "FEEDS", "SCREEN", "STALE"))
