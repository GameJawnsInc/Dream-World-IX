"""Fit the stock navipos dot pixels (vx, vy) against their autopilot world targets (tx, ty) per map.

Reads the table out of the Memoria clone's ff9.cs (engine source, read-only)."""
import re
import sys

src = open(sys.argv[1], encoding="utf-8-sig").read()
start = src.index("ff9.navipos[,] array3 = new ff9.navipos[2, 64];")
end = src.index("ff9.w_naviLocationPos = array3;")
body = src[start:end]
rows = {}
for m in re.finditer(r"array3\[(\d), (\d+)\] = new ff9\.navipos\s*\{([^}]*)\}", body):
    mp, i, fields = int(m.group(1)), int(m.group(2)), m.group(3)
    d = {k: int(v) for k, v in re.findall(r"(\w+) = (-?\d+)", fields)}
    rows[(mp, i)] = (d.get("vx", 0), d.get("vy", 0), d.get("tx", 0), d.get("ty", 0))

import numpy as np

for mp in (0, 1):
    pts = [(i, *rows[(mp, i)]) for i in range(64) if (mp, i) in rows]
    live = [p for p in pts if (p[1] | p[2]) != 0 and (p[3] or p[4])]
    print(f"map {mp}: {len(pts)} rows, {len(live)} with a dot and a target")
    x = np.array([p[3] / 256 for p in live]); z = np.array([p[4] / 256 for p in live])
    vx = np.array([p[1] for p in live], float); vy = np.array([p[2] for p in live], float)
    A = np.c_[x, np.ones_like(x)]
    (ax, bx), *_ = np.linalg.lstsq(A, vx, rcond=None)
    B = np.c_[z, np.ones_like(z)]
    (ay, by), *_ = np.linalg.lstsq(B, vy, rcond=None)
    rx = vx - (ax * x + bx); ry = vy - (ay * z + by)
    print(f"  vx = {ax:.5f} * x + {bx:.3f}   (1/a = {1/ax:.3f})  resid med {np.median(abs(rx)):.2f} p90 {np.percentile(abs(rx), 90):.2f} max {abs(rx).max():.2f}")
    print(f"  vy = {ay:.5f} * z + {by:.3f}   (1/a = {1/ay:.3f})  resid med {np.median(abs(ry)):.2f} p90 {np.percentile(abs(ry), 90):.2f} max {abs(ry).max():.2f}")
    worst = sorted(live, key=lambda p: -abs(p[1] - (ax * p[3] / 256 + bx)))[:5]
    for p in worst:
        print(f"    id {p[0]:2d} v=({p[1]},{p[2]}) t=({p[3]/256:.1f},{p[4]/256:.1f}) dx {p[1]-(ax*p[3]/256+bx):+.1f} dy {p[2]-(ay*p[4]/256+by):+.1f}")
    zero = [p[0] for p in pts if (p[1] | p[2]) == 0]
    print(f"  zero-dot ids: {zero}")
    notarget = [p[0] for p in pts if (p[1] | p[2]) != 0 and not (p[3] or p[4])]
    print(f"  dot but no target: {notarget}")
