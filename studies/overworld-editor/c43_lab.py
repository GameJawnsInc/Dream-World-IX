"""Rung C43's lab: the boat's handling, in game (the TransportControls.csv stock Memoria reads at every world load).

    py tools/play.py studies/overworld-editor/c43_lab.py --label c43-boat-stock      # no table of the folder's own
    py -m ff9mapkit world-handling --mod-folder FF9CustomMap-world --vehicle boat --speed 480
    py tools/play.py studies/overworld-editor/c43_lab.py --label c43-boat-480

THE ROUTE is C42's (``c42_lab.board``): New Game -> field 750 with scenario 9500, the boat mode [190] = 7 and its
record poked -> its world exit -> world 9003 aboard the Blue Narciss at (674.7, -1188.4), open sea.

SPEED: turn the hull east (bearing 0: over 1000 units of open water on the census's water raster), hold forward for
:data:`HOLD_S` seconds and sample the hull's position against ``world.ticks`` (the engine's ``w_frameCounter``). The
steady rate (a least-squares slope once the hull has settled, :data:`SETTLE_TICKS` in) must be the model's
``speed * 127 / 4 / 256 / 32`` units a tick within :data:`TOL`, for the speed the table the game reads gives the boat
(read through the kit, ``world.handling.current``). The calibration is the run with no table of the folder's own
(the game's 240: the model says 0.930); the check can fail -- a wrong model, a table the game did not read.

BEACH (every run): back to C42's start, sail at the (10,18) beach the kit made: the hull must stop on the wash (53)
and Cancel must put the party ashore. A faster hull COASTS further once the stick is let go (its speed falls by an
eighth a tick: about :data:`COAST_TICKS` steps), so the lab lets go earlier by the extra coast, as a player learns to;
letting go where C42 did, the 480 hull ran onto the sand line and slid round the islet's end (run c43-boat-480).
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from harness import HarnessError                                       # noqa: E402

_spec = importlib.util.spec_from_file_location("c42_lab", HERE / "c42_lab.py")
C42 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C42)
V = C42.V

KIT = HERE.parents[1] / "ff9mapkit"
BEARING = 0.0                     # east from C42's start: open water past x 1800 (wrapping)
HOLD_S = 6.0
SETTLE_TICKS = 60                 # the hull's speed settles toward its target by 1/8 a tick (p2 = 8)
TOL = 0.03
MODEL = 127.0 / 4.0 / 256.0 / 32.0  # units a tick per unit of speed_move, a hull at full stick (ff9.w_movementShipOperation)
STOCK_SPEED = 240
COAST_TICKS = 7                   # after the stick is let go the hull's speed falls by 1/8 a tick: it coasts ~7 steps


def table_speed() -> tuple:
    """(the boat's speed in the table the game reads, that table's path), through the kit."""
    sys.path.insert(0, str(KIT))
    from ff9mapkit.world import handling as H
    cur = H.current("FF9CustomMap-world")
    return cur["rows"][7]["speed"], cur["reads"]


def straight(g, seconds: float) -> list:
    """Hold forward ``seconds`` and sample (ticks, x, z) as fast as the state comes."""
    frames = int(seconds * 70) + 30
    g.send(f"hold up {frames}", wait=False)
    t0, out = time.time(), []
    while time.time() - t0 < seconds:
        st = g.state
        if st.world_x is not None and st.world_ticks is not None and st.world_ticks >= 0:
            out.append((int(st.world_ticks), float(st.world_x), float(st.world_z)))
        time.sleep(0.03)
    try:
        g.release("up")
    except Exception:                                      # noqa: BLE001 -- a release must never mask the finding
        pass
    return out


def steady_rate(samples, bearing: float) -> dict:
    """Least-squares units per tick along ``bearing`` over the samples past SETTLE_TICKS."""
    if len(samples) < 8:
        return {"rate": None, "n": len(samples)}
    u = (math.cos(math.radians(bearing)), math.sin(math.radians(bearing)))
    t0, x0, z0 = samples[0]
    pts = [(t - t0, (x - x0) * u[0] + (z - z0) * u[1]) for t, x, z in samples]
    pts = [p for p in pts if p[0] >= SETTLE_TICKS]
    ts = sorted({p[0] for p in pts})
    pts = [next(p for p in pts if p[0] == t) for t in ts]          # one sample a tick
    if len(pts) < 8:
        return {"rate": None, "n": len(pts)}
    n = len(pts)
    mt, ma = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    num = sum((p[0] - mt) * (p[1] - ma) for p in pts)
    den = sum((p[0] - mt) ** 2 for p in pts)
    rate = num / den if den else None
    return {"rate": None if rate is None else round(rate, 4), "n": n, "ticks": [pts[0][0], pts[-1][0]],
            "along": round(pts[-1][1] - pts[0][1], 3)}


def run(g):
    out = {"t": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        speed, reads = table_speed()
        out["table"] = {"boat_speed": speed, "reads": reads}
        want = round(speed * MODEL, 4)
        C42.board(g, out)
        leg = out.setdefault("speed", {})
        V.tp(g, *C42.BEACH_FROM)
        leg["heading"] = V.hull_steer(g, C42.BEACH_FROM, BEARING, leg)
        V.tp(g, *C42.BEACH_FROM)
        V.settle3(g)
        samples = straight(g, HOLD_S)
        leg["samples"] = len(samples)
        leg["fit"] = steady_rate(samples, BEARING)
        leg["model"] = want
        got = leg["fit"]["rate"]
        g.check(got is not None and abs(got - want) <= TOL * want,
                f"the hull's steady speed is the table's {speed} (model {want} u/tick)",
                json.dumps(leg["fit"]))
        g.shot("c43-boat-open-sea")
        beach = out.setdefault("beach", {})
        # let go earlier by the extra coast a faster hull carries (the first 480 run let go where C42 did, coasted
        # 13u onto the sand line and slid round the islet's east end)
        let_go = C42.NEAR_FOAM_Z - COAST_TICKS * (want - STOCK_SPEED * MODEL)
        beach["let_go_z"] = round(let_go, 2)
        st = C42.sail_at(g, C42.BEACH_FROM, C42.BEACH_BEARING, beach,
                         done=lambda s: s.world_z is not None and s.world_z > let_go)
        g.shot("c43-boat-at-beach")
        g.check(beach["hold"]["outcome"] == "done" and st.get("topo") == 53,
                "the hull stopped on the beach's landable wash (53)", json.dumps(st))
        after = C42.cancel_and_read(g, beach)
        g.check(after.get("ctl") == 0 and after.get("topo") in C42.LANDED_TOPO,
                "Cancel put the party ashore on the beach", json.dumps(after))
        g.shot("c43-ashore")
    finally:
        (g.run_dir / "c43_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
