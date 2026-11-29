r"""THE GAME CHECK -- every read an archived in-game cast shows must be in the kit's draw census.

    py cast_log_check.py                       # every archived probe log; exit 1 if a read is missing
    py cast_log_check.py --log <one log>

The draw census is a union of headless rolls: every container run from a few starting states of the
effect programs' random generator (``RECENSUS.md``, *The dice*).  An in-game cast is a roll from a state
NO headless run started from -- whatever the effects before it in that launch left the generator at.
So the archived probe logs are the one sample of the dice the census did not choose, and the claim "a
row is in the table if any roll read it" has a consequence that can fail: **every read a log shows must
already be in the table.**  This runner holds the table to it.  A read that is missing is a finding for
the record, with its count, and is never tuned away.

THE GRAIN, which is the log's and no finer.  A mesh key is a page, a depth and a CLUT
(``cast_battery_score.decode_key``), and the logs carry two kinds of row:

* a UVR row (logs since the s77 probe) is one key's u,v BOUND on one frame -- so the read is "this depth,
  this CLUT, somewhere in the cells the bound reaches";
* a MESH row (every log) names the key alone -- so the read is "this depth, this CLUT, somewhere on the
  key's page".

A read is IN THE CENSUS when a row has that depth and CLUT at one of those cells.  A bound is not a
fragment and a page is not a cell, so this is the strongest statement the rows support; it is weaker
than the census's own (which books fragments), and it is the direction that matters: the game never
draws a (page, depth, CLUT) the union lacks.

Two kinds of read are not the draw census's to hold.  A 15bpp read samples no upload's bytes once the
cast has a render target, so it is held to the ROUTES table instead (``render_target.ROUTES``: the page
must be one the census saw read at 15bpp).  And cells left of x 384 or above y 256 are the creature's
parts and the framebuffer: not scenery pages, not rows the census could have.  That edge costs the
MESH rows one class: an 8bpp page whose origin is left of 384 spans a creature column and the first
scenery column, and a row that names only the key cannot say which it read.  Those are counted as
STRADDLING and not scored; where the same key has a bound, the bound decides.

THE ROLL'S FALSIFIER (``roll_falsifier``).  The same check against the rows ONE roll of the census read
is what a one-roll table would have been held to.  It has something to say only for an OPEN container,
one with a row some roll lacks; the logs hold nine casts of one, ef294 (``open_container_cast.py``,
``RECENSUS.md`` section 11a), and four of its sixteen rolls miss reads those casts made.

Reads `C:\gd\SCRATCH\summon-format` ONLY (the archived logs) and the kit's tables; runs no plugin.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import census_dirs as CD                                          # noqa: E402
import cast_battery_score as CB                                   # noqa: E402  (sets up sys.path)

LOGS = os.path.join(CD.CORPUS, "repaint-w6b", "capture-logs")


def read_casts(log: str) -> Dict[int, List[dict]]:
    """``{effect: [cast, ...]}``, a cast being ``{key: {"frames": set, "bounds": [(u0, u1, v0, v1)]}}``
    over its MESH and UVR rows.  A frame number that goes backwards starts a new cast of that effect
    (the rule ``raster.read_probe_log`` and ``channel_d_verdict.read_casts`` use)."""
    casts: Dict[int, List[dict]] = defaultdict(list)
    last: Dict[int, int] = {}
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith(("UVR,", "MESH,")):
                continue
            p = line.rstrip("\n").split(",")
            if len(p) < 6:
                continue
            try:
                ef, frame = int(p[1]), int(p[2])
            except ValueError:
                continue
            if ef not in last or frame < last[ef]:
                casts[ef].append({})
            last[ef] = frame
            rec = casts[ef][-1].setdefault(p[4].upper(), {"frames": set(), "bounds": set()})
            rec["frames"].add(frame)
            if p[0] == "UVR" and len(p) >= 11:
                rec["bounds"].add((int(p[7]), int(p[8]), int(p[9]), int(p[10])))
    return casts


def groups(cast: dict) -> Dict[tuple, dict]:
    """One cast's textured reads at the log's grain: ``{(bpp, CLUT or None, page x, page y): {"cells",
    "frames", "grain"}}`` -- the cells its bounds reach, or its whole page where the log has no bound."""
    out: Dict[tuple, dict] = {}
    for key, rec in cast.items():
        try:
            kv = int(key, 16)
        except ValueError:
            continue
        if not kv & CB.HAS_TEXTURE:
            continue
        k = CB.decode_key(kv)
        if k["tp"] not in CB.DEPTHS:
            continue
        bpp = CB.DEPTHS[k["tp"]][0]
        g = out.setdefault((bpp, None if bpp == 15 else k["clut"], k["tx"] * 64, k["ty"] * 256),
                           {"cells": set(), "frames": set(), "grain": "bound"})
        g["frames"] |= rec["frames"]
        if rec["bounds"]:
            for b in rec["bounds"]:
                g["cells"] |= CB.bound_cells(k, *b)
        else:
            g["cells"] |= CB.page_cells(k)
            g["grain"] = "page"
    return out


def held(effect: int, reads=None, routes=None) -> set:
    """What the kit's tables hold for one effect, at the check's grain: ``(bpp, CLUT, cell)`` for every
    draw-census row, and ``(15, None, page)`` for every page the routes census saw read at 15bpp."""
    from ff9mapkit.summons import draw_census as DC
    from ff9mapkit.summons import render_target as RT
    want = set()
    for rd in (DC.READS.get(int(effect), ()) if reads is None else reads):
        for clut in ([None] if rd.bpp == 15 or not rd.cluts else [c for c, _n in rd.cluts]):
            want.add((rd.bpp, clut, tuple(rd.cell)))
    for r in (RT.ROUTES.get(int(effect), ()) if routes is None else routes):
        want.add((15, None, tuple(r.page)))
    return want


def check_cast(effect: int, cast: dict, reads=None, routes=None) -> dict:
    """One cast against the tables: its reads on the scenery surface, those in the census, and the rest."""
    want = held(effect, reads, routes)
    rep = {"on_surface": 0, "in_census": 0, "routed_15bpp": 0, "off_surface": 0, "straddling": 0,
           "missing": []}
    for (bpp, clut, px, py), g in sorted(groups(cast).items(), key=lambda kv: str(kv[0])):
        on = [c for c in g["cells"] if c[0] >= CB.SURFACE_X and c[1] >= CB.SURFACE_Y]
        if not on:
            rep["off_surface"] += 1
            continue
        if g["grain"] == "page" and not (px >= CB.SURFACE_X and py >= CB.SURFACE_Y):
            rep["straddling"] += 1                 # the key alone cannot say it reached a scenery column
            continue
        rep["on_surface"] += 1
        if bpp == 15 and (15, None, (px, py)) in want:
            rep["routed_15bpp"] += 1
        elif any((bpp, clut, c) in want for c in g["cells"]):
            rep["in_census"] += 1
        else:
            rep["missing"].append({"bpp": bpp, "clut": list(clut) if clut else None, "page": [px, py],
                                   "cells": sorted(list(c) for c in on), "grain": g["grain"],
                                   "frames": [min(g["frames"]), max(g["frames"]), len(g["frames"])]})
    return rep


def run(logs: Optional[List[str]] = None, say=print) -> dict:
    """Every archived log against the tables.  ``{"logs", "casts", "effects", "on_surface", "in_census",
    "routed_15bpp", "missing": [...]}`` -- ``missing`` is the finding."""
    from ff9mapkit.summons import draw_census as DC
    logs = sorted(glob.glob(os.path.join(LOGS, "*.log"))) if logs is None else list(logs)
    tot = {"logs": 0, "casts": 0, "effects": set(), "on_surface": 0, "in_census": 0, "routed_15bpp": 0,
           "straddling": 0, "uncensused": set(), "missing": [], "by_log": {}}
    for log in logs:
        casts = read_casts(log)
        row = {"casts": 0, "effects": [], "on_surface": 0, "in_census": 0, "routed_15bpp": 0, "straddling": 0,
               "missing": 0}
        for ef, cs in sorted(casts.items()):
            if not DC.censused(ef):
                tot["uncensused"].add(ef)
                continue
            for i, cast in enumerate(cs):
                rep = check_cast(ef, cast)
                if not rep["on_surface"] and not rep["off_surface"] and not rep["straddling"]:
                    continue                                   # a cast with no textured mesh logged
                row["casts"] += 1
                for k in ("on_surface", "in_census", "routed_15bpp", "straddling"):
                    row[k] += rep[k]
                row["missing"] += len(rep["missing"])
                for m in rep["missing"]:
                    tot["missing"].append(dict(m, log=os.path.basename(log), effect=ef, cast=i))
            row["effects"].append(ef)
        if not row["casts"]:
            continue
        tot["logs"] += 1
        tot["casts"] += row["casts"]
        tot["effects"] |= set(row["effects"])
        for k in ("on_surface", "in_census", "routed_15bpp", "straddling"):
            tot[k] += row[k]
        tot["by_log"][os.path.basename(log)] = row
        say("   %-58s %2d cast(s) of %2d effect(s): %4d read(s) on the surface, %4d in the census, "
            "%3d routed 15bpp, %d MISSING (%d straddling, not scored)"
            % (os.path.basename(log)[:58], row["casts"], len(row["effects"]), row["on_surface"],
               row["in_census"], row["routed_15bpp"], row["missing"], row["straddling"]))
    tot["effects"], tot["uncensused"] = sorted(tot["effects"]), sorted(tot["uncensused"])
    return tot


def falsifier(log: str, effect: int) -> int:
    """THE FALSIFIER.  Withhold from the table every row of one effect's most-read CLUT at one depth, and
    the check must name reads of that log as missing.  Returns how many it named."""
    from ff9mapkit.summons import draw_census as DC
    import dataclasses
    rows = [r for r in DC.READS[effect] if r.bpp != 15 and r.cluts]
    target = max(rows, key=lambda r: r.screen + r.target)
    clut, bpp = max(target.cluts, key=lambda c: c[1])[0], target.bpp
    cut = []
    for r in DC.READS[effect]:
        if r.bpp == bpp:
            keep = tuple((c, n) for c, n in r.cluts if c != clut)
            if not keep:
                continue
            r = dataclasses.replace(r, cluts=keep, clut_rolls=())
        cut.append(r)
    casts = read_casts(log).get(effect, [])
    return sum(len(check_cast(effect, c, reads=tuple(cut))["missing"]) for c in casts)


def one_roll(effect: int, roll: int = 0) -> tuple:
    """The table as ONE roll of the census would have left it: the rows of ``effect`` that roll read, each
    with only the CLUTs that roll read through (``Read.rolls`` / ``clut_rolls``, the rows' masks)."""
    from ff9mapkit.summons import draw_census as DC
    import dataclasses
    keep = []
    for r in DC.READS[effect]:
        if not r.rolls >> roll & 1:
            continue
        if r.cluts and r.clut_rolls:
            pairs = [(c, m) for c, m in zip(r.cluts, r.clut_rolls) if m >> roll & 1]
            if not pairs:
                continue
            r = dataclasses.replace(r, cluts=tuple(c for c, _m in pairs), clut_rolls=tuple(m for _c, m in pairs))
        keep.append(r)
    return tuple(keep)


def roll_falsifier(log: str, effect: int, roll: int = 0) -> List[dict]:
    """THE ROLL'S FALSIFIER.  Hold one effect's casts in one log to what ONE roll of the census read, the
    table a one-roll regeneration would have shipped.  Returns the reads it names missing, each with its
    cast: where a cast made a read that roll lacks, the union is what stands between the game and a table
    that misses it.  Empty when no cast in the log left that roll's rows."""
    reads = one_roll(effect, roll)
    out = []
    for i, cast in enumerate(read_casts(log).get(effect, [])):
        for m in check_cast(effect, cast, reads=reads)["missing"]:
            out.append(dict(m, cast=i))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", action="append", help="one probe log (default: every archived one)")
    ap.add_argument("--json", help="write the full result here (SCRATCH only)")
    a = ap.parse_args(argv)
    print("THE GAME CHECK -- the archived casts' reads against the kit's draw census")
    tot = run(a.log)
    print("   %d log(s), %d cast(s) of %d censused effect(s): %d read(s) on the scenery surface -- %d in "
          "the draw census, %d routed 15bpp, %d MISSING; %d straddling the surface's edge, not scored"
          % (tot["logs"], tot["casts"], len(tot["effects"]), tot["on_surface"], tot["in_census"],
             tot["routed_15bpp"], len(tot["missing"]), tot["straddling"]))
    for m in tot["missing"]:
        print("      MISSING ef%03d cast %d (%s): %dbpp CLUT %s on page %s, cells %s, f%d-%d (%d), %s grain"
              % (m["effect"], m["cast"] + 1, m["log"], m["bpp"], m["clut"], m["page"], m["cells"],
                 m["frames"][0], m["frames"][1], m["frames"][2], m["grain"]))
    if a.json:
        repo = os.path.normcase(os.path.normpath(os.path.join(_HERE, "..", "..", "..")))
        if os.path.normcase(os.path.abspath(a.json)).startswith(repo + os.sep):
            raise SystemExit("refusing to write log-derived output inside the repository")
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(tot, indent=1, default=list), encoding="utf-8")
    return 1 if tot["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
