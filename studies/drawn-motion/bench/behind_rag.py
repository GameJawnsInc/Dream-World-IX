"""The Offering Shrine's rag with a person behind it: does the moving cloth draw over them, all the way round the loop?

    py tools/play.py studies/drawn-motion/bench/behind_rag.py

Of the flags that move, only this one hangs where people walk. Everyone whose body crosses the cloth on the screen stands
behind it (measured on the walkmesh, 1,804 places), so that is the case looked at: two places on the path behind the stick.
Frames only; a person reads them.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "studies" / "aerie-campaign" / "blockout"))
import walk_room  # noqa: E402

FIELD, SEEN = 31706, 10448                               # the room, and the flag its opening scene waits on
PLACES = [(-560, -1240), (-530, -1420)]


def look(g, tag, n):
    for k in range(0, n, 12):
        g.send(*[s for i in range(k, min(n, k + 12)) for s in (f"shot {tag}-{i:03d}", "wait 1")], timeout=120.0)


def run(g):
    g.newgame()
    g.flag(SEEN, True)
    g.warp(FIELD, entrance=1)
    room = walk_room.RM.Room("shrine")
    prior, wm = walk_room.prior_of(g, room), walk_room.walkmesh_of(g, room)
    for n, (x, z) in enumerate(PLACES):
        g.route_to(x, z, smooth=True, unstick=True, basis="prior", prior=prior, walkmesh=wm, timeout=40.0)
        g.wait_frames(30)
        at = walk_room.where(g.state)
        g.check(walk_room.dist(at, (x, z)) <= 60, f"stands behind the rag, place {n}", f"at {at}, wanted {(x, z)}")
        g.timescale(0.2)
        try:
            look(g, f"place{n}", 48)
        finally:
            g.timescale(1.0)
