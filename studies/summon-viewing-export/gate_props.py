r"""THE PROP CAPTURE GATES (viewing plan R5a) -- the capture's arena and VRAM log, on real casts.

Run through ``view_gates.py g5`` (it owns the install path, the plugin cache and the exit codes). Each
capture is made by the kit's own ``cast.capture_effect(props=True)`` -- the CLI's path -- through the
user's own plugin, and kept under ``OUT`` (local only: a capture holds a stock container).

G5a -- every primitive the plugin returned lies WHOLE in its own tick's packet arena: its head and body,
``0 <= offset`` and ``offset + 4 + body <= cursor``, on every frame, and no tick's arena start went unread. CONTROL: the same packets measured against the OTHER
arena half (the half the neighbouring tick drew into) must almost never land inside it (at most
``G5A_CTL_MAX``) -- otherwise "inside this tick's arena" could not tell the halves apart.

G5b -- replaying the capture's VRAM log from its fill (``summons.view.vram.replay``) reaches the run's VRAM
sha on EVERY frame. CONTROL: dropping the moves (MOVE_IMAGE requests and the walk's executed DR_MOVEs) must
diverge on some frame after the first move. An effect with no move cannot fail that control: it is reported
as such, never counted as a pass of the control.

Also measured (no verdict, the R5b inputs): the capture's size and time, the effect slots, the in-memory
GEOMs and how many join a container GEOM by header AND vertex pool (a twin shares the header; the pool
tells it apart), the VRAM log by kind and phase, the view words.
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.summons import container as EC  # noqa: E402
from ff9mapkit.summons.view import cast, vram as V  # noqa: E402

OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\g5")
#: the other arena half may hold at most this share of a tick's packets
G5A_CTL_MAX = 0.01
#: the kit's own default: the longest cast (Ark ef381) captured with props in 25 s (32.6 MB)
TIMEOUT = 300.0


def capture(ef: int, game: Path, cache: Path, recapture: bool = False):
    t0 = time.time()
    path, cap, reused = cast.capture_effect(ef, game=game, out=OUT / ("ef%03d" % ef), cache=cache, props=True,
                                            reuse=not recapture, timeout=TIMEOUT)
    return path, cap, reused, time.time() - t0


def g5a(cap) -> dict:
    starts = sorted({a["start"] for a in cap.arena if a["start"] is not None})
    n = inside = unknown = ctl_n = ctl_in = 0
    for (row, _otz, body), off in zip(cap.prims, cap.prim_off):
        a = cap.arena[row]
        if off < 0 or a["start"] is None or a["cursor"] is None:
            unknown += 1
            continue
        n += 1
        span = 4 + len(body)                                     # the packet's head word, then its body
        inside += 0 <= off and off + span <= a["cursor"]
        for other in starts:
            if other != a["start"]:
                ctl_n += 1
                there = a["start"] + off - other
                ctl_in += 0 <= there and there + span <= a["cursor"]
    no_start = sum(1 for a in cap.arena if a["start"] is None or a["cursor"] is None)
    return {"n": n, "inside": inside, "unknown": unknown, "no_start_rows": no_start, "halves": len(starts),
            "ctl_n": ctl_n, "ctl_in": ctl_in}


def g5b(cap) -> dict:
    got = V.replay(cap)
    equal = sum(a == b for a, b in zip(got, cap.vram_sha))
    moves = [op for op in cap.vram_ops if op[3] in ("move", "dr_move") and op[4][2] > 0 and op[4][3] > 0]
    first = min((op[1] for op in moves), default=None)
    ctl = V.replay(cap, drop=("move", "dr_move"))
    differs = sum(a != b for a, b in zip(ctl, cap.vram_sha))
    return {"rows": len(got), "equal": equal, "moves": len(moves), "first_move_row": first, "ctl_differs": differs}


def _geom_sig(head: bytes) -> tuple:
    bc, mc = head[2], head[3]
    d0 = 0x18 + 4 * (bc - 1)
    return (bc, mc, head[0x18:d0], b"".join(head[d0 + 0x28 * i:d0 + 0x28 * i + 0x14] for i in range(mc)))


def geom_join(cap) -> dict:
    """Each in-memory GEOM against the container's: by header signature, then by vertex pool."""
    by_sig = {}
    for g in EC.scan_geom(cap.container):
        head = cap.container[g.base:g.base + g.p_mesh_table + 0x28 * g.mesh_count]
        pool = b"".join(cap.container[g.base + m.p_positions:g.base + m.p_positions + 8 * m.n_vert] for m in g.meshes)
        by_sig.setdefault(_geom_sig(head), []).append((g.base, pool))
    out = Counter()
    for rec in cap.geoms:
        cands = by_sig.get(_geom_sig(rec["head"]), [])
        exact = [b for b, pool in cands if pool == rec["pool"]]
        out["records"] += 1
        out["sig_none" if not cands else "sig_one" if len(cands) == 1 else "sig_twins"] += 1
        out["pool_one" if len(exact) == 1 else "pool_none" if not exact else "pool_many"] += 1
    return dict(out)


def measure(cap, path: Path, seconds: float) -> dict:
    per_row = Counter(s["row"] for s in cap.effslots)
    kinds = Counter((op[2], op[3]) for op in cap.vram_ops)
    views = Counter(a["view"] for a in cap.arena)
    return {"bytes": path.stat().st_size, "seconds": round(seconds, 1), "rows": len(cap.camera),
            "prims": len(cap.prims), "gap_bytes": sum(len(d) for _r, _o, d in cap.gaps),
            "effslot_rows": len(cap.effslots), "max_active": max(per_row.values(), default=0),
            "slots_with_geom": sum(1 for s in cap.effslots if s["geom"] >= 0),
            "m_in_arena": sum(1 for s in cap.effslots if s["m_off"] >= 0),
            "geoms": len(cap.geoms), "vram_ops": dict(sorted(kinds.items())), "uploads": len(cap.uploads),
            "upload_bytes": sum(len(u) for u in cap.uploads), "views": len(views),
            "view_moved_in_tick": sum(1 for a in cap.arena if a["view_pre"] != a["view"])}


def one(ef: int, game: Path, cache: Path, recapture: bool = False) -> dict:
    path, cap, reused, seconds = capture(ef, game, cache, recapture)
    return {"ef": ef, "reused": reused, "g5a": g5a(cap), "g5b": g5b(cap), "geom_join": geom_join(cap),
            "measure": measure(cap, path, seconds)}


__all__ = ["one", "g5a", "g5b", "geom_join", "measure", "G5A_CTL_MAX", "OUT"]
