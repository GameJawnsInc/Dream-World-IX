"""How much floor does a stock door leave for the walk-out? A census over the game's own fields.

    cd ff9mapkit && py ../studies/aerie-campaign/checks/door_runway_census.py

A stock exit region's tag 2 runs CalculateExitPosition (the player projected onto the region's first edge,
q0 -> q1), ExitField (he walks toward that point with control off), a white fade of 24 frames and a Wait(25),
then Field(). So he keeps moving for about 25 frames after the trigger. This measures, per stock gateway:

  * depth   -- from the region's far (inner) side to its exit edge q0 -> q1: how far he is from the exit line
               when the trigger fires;
  * beyond  -- how far the walkmesh goes on PAST the exit edge, straight out from its middle;
  * runway  -- how far he can travel from the inner side before the floor ends, along the same line.

Prints the quartiles. Read-only; needs the game install (the kit's extract cache).
"""
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(ROOT), ff9mapkit.__file__
from ff9mapkit import eventscan, extract  # noqa: E402

STEP = 20.0


def floor_run(mesh, start, d, limit=3000.0):
    """How far the walkmesh runs from ``start`` along unit ``d`` (0 when ``start`` itself is off it)."""
    t = 0.0
    while t <= limit:
        if mesh.point_on_walkmesh(int(round(start[0] + d[0] * t)), int(round(start[1] + d[1] * t))) is None:
            return max(0.0, t - STEP)
        t += STEP
    return limit


def main():
    rows = []
    ids = sorted({int(l.split("\t")[1]) for l in (ROOT / "reference" / "field-manifest.tsv").read_text(
        encoding="utf-8").splitlines()[1:] if l.split("\t")[1].strip().lstrip("-").isdigit()})
    for fid in ids:
        try:
            eb = extract.extract_event_script(str(fid))
            gws = eventscan.scan_gateways(eb)
            if not gws:
                continue
            mesh = extract.stock_walkmesh(int(fid))
        except Exception:                                  # noqa: BLE001 -- a field the reader cannot open
            continue
        for g in gws:
            z = g.get("zone")
            if not z or len(z) < 4:
                continue
            q0, q1 = z[0], z[1]
            mid = ((q0[0] + q1[0]) / 2.0, (q0[1] + q1[1]) / 2.0)
            back = ((z[2][0] + z[3][0]) / 2.0, (z[2][1] + z[3][1]) / 2.0)
            dx, dz = mid[0] - back[0], mid[1] - back[1]
            depth = (dx * dx + dz * dz) ** 0.5
            if depth < 1.0:
                continue
            d = (dx / depth, dz / depth)
            beyond = floor_run(mesh, mid, d)
            inside = mesh.point_on_walkmesh(int(round(back[0])), int(round(back[1]))) is not None
            runway = floor_run(mesh, back, d) if inside else None
            rows.append((int(fid), g["entry"], depth, beyond, runway))
    def q(vals):
        vals = sorted(vals)
        qs = statistics.quantiles(vals, n=4)
        return f"quartiles {qs[0]:.0f} / {qs[1]:.0f} / {qs[2]:.0f}, min {vals[0]:.0f}, max {vals[-1]:.0f}, n {len(vals)}"
    print("stock gateways measured:", len(rows), "in", len({r[0] for r in rows}), "fields")
    print("depth  (inner side -> exit edge):", q([r[2] for r in rows]))
    print("beyond (floor past the exit edge):", q([r[3] for r in rows]))
    rw = [r[4] for r in rows if r[4] is not None]
    print("runway (inner side -> floor's end):", q(rw))
    print("exit edge's middle OFF the floor:", sum(1 for r in rows if r[3] == 0.0 and
          r[4] is not None and r[4] < r[2]), "of", len(rows))
    for lim in (200, 300, 500, 750):
        print(f"  runway under {lim}: {sum(1 for v in rw if v < lim)} of {len(rw)}")


if __name__ == "__main__":
    main()
