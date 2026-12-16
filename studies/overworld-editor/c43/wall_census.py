"""THE NARROWEST WALLS on the stock map, per kind of ground a vehicle may be given (rung C43).

    py studies/overworld-editor/c43/wall_census.py [--discs 1,4] [--out walls.json] [--png DIR]

For each disc and each ray kind (``sky``: on foot and flying; ``water``: a hull), the topograph raster of the whole
map (``world.vehiclewalls.topo_raster``), then for each of the six ground sets the stock vehicles use (walking; the
light blue, red and deep blue chocobos; the Blue Narciss; the airships), the walls between the regions it may stand
on (``vehiclewalls.walls``), narrowest first. The instrument's calibration: every stock vehicle's own step must be
under the narrowest wall of its own set on its own ray kind (stock does not hop its own map) -- printed per row.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
KIT = HERE.parents[3] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402
assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__
sys.path.insert(0, str(HERE.parent))
import vehiclewalls as VW  # noqa: E402

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX"
BASE = Path(GAME) / "StreamingAssets" / "Data" / "World" / "TransportControls.csv"
SETS = {"walking": 0, "light-blue": 2, "red": 3, "deep-blue": 4, "boat": 7, "airship": 8}
NAMES = ["walking", "yellow", "light blue", "red", "deep blue", "gold", "gold flying", "Blue Narciss", "Hilda Garde",
         "Invincible"]


def stock_rows():
    rows = [ln.split(";") for ln in BASE.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return [{"type": int(r[0]), "speed": int(r[2]), "limit": (int(r[17]), int(r[18]))} for r in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--discs", default="1,4")
    ap.add_argument("--out", default=str(HERE.parent / "walls.json"))
    ap.add_argument("--png", default=None)
    a = ap.parse_args()
    import numpy as np
    rows = stock_rows()
    out = {"res": VW.RES, "margin": VW.MARGIN, "big_area": VW.BIG_AREA, "water_ray": VW.WATER_RAY, "discs": {}}
    for disc in [int(d) for d in a.discs.split(",")]:
        for kind in ("sky", "water"):
            t0 = time.time()
            rast = VW.raster(disc, kind=kind, game=GAME)
            grid = rast.topo
            print(f"disc {disc} {kind}: raster {time.time() - t0:.1f}s, miss {np.mean(grid == VW.MISS):.4%}", flush=True)
            if a.png:
                from PIL import Image
                Path(a.png).mkdir(parents=True, exist_ok=True)
                Image.fromarray(((grid.astype(np.int32) * 4) % 256).astype(np.uint8)).save(
                    Path(a.png) / f"topo-d{disc}-{kind}.png")
            for name, row in SETS.items():
                legal_topos = VW.legal_set(*rows[row]["limit"])
                legal = np.isin(grid, sorted(legal_topos))
                t1 = time.time()
                res = VW.walls(legal, rast=rast)
                out["discs"].setdefault(str(disc), {}).setdefault(kind, {})[name] = res
                w0 = res["walls"][0] if res["walls"] else None
                print(f"  {name:10s} regions {res['regions']:6d} big {res['big']:4d}  narrowest "
                      f"{w0['width'] if w0 else '-'} at {w0['at'] if w0 else '-'}  ({time.time() - t1:.1f}s)  next "
                      f"{[(w['width'], w['at']) for w in res['walls'][1:]]}", flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("calibration (stock's own step vs the narrowest wall of its own set and ray):")
    by_limit = {tuple(rows[r]["limit"]): n for n, r in SETS.items()}
    for i, r in enumerate(rows[:10]):
        kind = "water" if r["type"] == 2 else "sky"
        name = by_limit[tuple(r["limit"])]
        widths = [out["discs"][d][kind][name]["walls"][0]["width"] for d in out["discs"]
                  if out["discs"][d][kind][name]["walls"]]
        step = r["speed"] * VW.step_per_unit(r["type"])
        wall = min(widths) if widths else float("inf")
        print(f"  {NAMES[i]:12s} step {step:.3f}u  narrowest wall ({name}, {kind}) {wall}u  "
              f"{'OK' if step < wall else 'HOPS'}  ceiling {VW.speed_ceiling(wall, r['type']) if widths else '-'}")


if __name__ == "__main__":
    main()
