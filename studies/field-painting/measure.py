#!/usr/bin/env python3
"""Measure what every real room's picture is made of: values, saturation, colour temperature, detail
and what the light layers do.

    py studies/field-painting/measure.py [--jobs 6] [--pattern alxt]     # -> out/style.json
    py studies/field-painting/measure.py --fine                          # -> out/fine_detail.json (40 rooms)
    py studies/field-painting/measure.py --summary                       # print the guide's tables

Reads the user's own install through the kit; out/ is gitignored. The numbers are measurements of the
art, not the art.
"""
import argparse
import json
import sys
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE / "out"

import paintlib as P


def _one(folder):
    import censuslib as L
    import paintlib as P
    f = L.load_field(folder, pixels=True)
    if not f["cams"] or f["canvas"][0][0] <= 0 or f["atlas"] is None or not f["ts"]:
        return None
    plate, lit, mask, light = P.room_arrays(f, 0)
    rec = {"folder": folder, "zone": f["zone"], "canvas": list(f["canvas"][0]), "cam": f["camdesc"][0]}
    rec["plate"] = P.picture_stats(plate, mask)
    rec["lit"] = P.picture_stats(lit, mask)
    rec["lights"] = P.light_stats(f, plate, lit, mask, light)
    return rec


def _bundle(folders):
    out = []
    for folder in folders:
        try:
            out.append((folder, _one(folder), None))
        except Exception:                               # noqa: BLE001 - one odd field must not end the run
            out.append((folder, None, traceback.format_exc(limit=3)))
    return out


def run(a):
    import ff9mapkit.extract as X
    assert "worktrees" in X.__file__ or a.any_tree, X.__file__
    index = X.build_field_index(verbose=False)
    by_bundle = {}
    for folder, _area, _mapid in X.list_fields(a.pattern):
        by_bundle.setdefault(index[folder], []).append(folder)
    OUT.mkdir(exist_ok=True)
    t0, recs, errors = time.time(), {}, {}
    with Pool(a.jobs) as pool:
        for chunk in pool.imap_unordered(_bundle, by_bundle.values()):
            for folder, rec, err in chunk:
                if err:
                    errors[folder] = err
                elif rec:
                    recs[folder] = rec
            print(f"  {len(recs)} rooms  {time.time() - t0:.0f}s  errors={len(errors)}", flush=True)
    (OUT / "style.json").write_text(json.dumps({"rooms": recs, "errors": errors}), encoding="utf-8")
    print(f"done: {len(recs)} rooms, {len(errors)} errors")
    for k, v in list(errors.items())[:8]:
        print("ERR", k, v.strip().splitlines()[-1])


def fine(n=40):
    """Detail finer than one game pixel in the art the INSTALL shows (a mod's upscaled atlas when one is
    active), on a random sample of rooms: slower than the rest, so it is its own step."""
    import os
    import random
    import tempfile

    import ff9mapkit.extract as X
    import numpy as np
    from PIL import Image
    recs = usable(json.loads((OUT / "style.json").read_text(encoding="utf-8"))["rooms"])
    keys = sorted(k for k, r in recs.items() if r["lit"]["coverage"] > 0.9)
    random.Random(11).shuffle(keys)
    out = {}
    with tempfile.TemporaryDirectory() as td:
        for k in keys[:n]:
            p = os.path.join(td, "f.png")
            try:
                if not X.compose_background(k, p, draw_footprint=False, camera_index=0):
                    continue
            except Exception as e:                       # noqa: BLE001
                print("skip", k, e)
                continue
            full = np.asarray(Image.open(p).convert("RGB"))
            s = full.shape[1] // recs[k]["canvas"][0]
            if s >= 2:
                out[k] = {"fine_detail": P.fine_detail(full, s), "scale": s,
                          "pixel_detail": recs[k]["plate"]["pixel_detail"]}
    v = [o["fine_detail"] for o in out.values()]
    ratio = [o["fine_detail"] / max(o["pixel_detail"], 0.1) for o in out.values()]
    print(f"{len(out)} rooms, install scale {sorted({o['scale'] for o in out.values()})}")
    print("  detail finer than a game pixel (5/25/50/75/95):", np.percentile(v, [5, 25, 50, 75, 95]).round(2))
    print("  as a share of the detail at one game pixel (25/50/75):", np.percentile(ratio, [25, 50, 75]).round(2))
    (OUT / "fine_detail.json").write_text(
        json.dumps({"rooms": out, "band": [float(x) for x in np.percentile(v, [5, 95])]}), encoding="utf-8")


# --------------------------------------------------------------------------- the guide's tables
def usable(recs):
    """Rooms whose picture decoded and fills its canvas (drops garbled decodes and near-empty canvases)."""
    return {k: r for k, r in recs.items()
            if r["lit"].get("pixels", 0) >= 20000 and r["lit"].get("coverage", 0) >= 0.5 and "s50" in r["lit"]}


def _q(vals, ps=(10, 25, 50, 75, 90)):
    import numpy as np
    vals = [v for v in vals if v is not None]
    return [round(float(x), 1) for x in np.percentile(vals, ps)] if vals else None


def summary():
    import numpy as np
    recs = usable(json.loads((OUT / "style.json").read_text(encoding="utf-8"))["rooms"])
    print(f"{len(recs)} rooms\n")
    print("as the player sees the room (lights applied)      p10    p25    p50    p75    p90")
    rows = [("darkest value (2nd percentile)", "v02"), ("shadow value (10th)", "v10"),
            ("lower quartile value", "v25"), ("middle value (median)", "v50"),
            ("upper quartile value", "v75"), ("light value (90th)", "v90"),
            ("brightest value (98th)", "v98"), ("share of picture below value 10", "dark_share"),
            ("share of picture above value 80", "bright_share"), ("saturation, median", "s50"),
            ("saturation, 90th percentile", "s90"), ("warm-hue share", "warm_share"),
            ("R minus B in the lights", "temp_light"), ("R minus B in the shadows", "temp_shadow"),
            ("saturation in the lights", "sat_light"), ("saturation in the shadows", "sat_shadow"),
            ("value step between neighbours", "step_mean"), ("share of hard steps (> 8)", "hard_edge_share"),
            ("share of steps under 1", "soft_share"), ("one-pixel detail", "pixel_detail"),
            ("share of flat 4x4 blocks", "flat_share")]
    for label, key in rows:
        mul = 100 if key.endswith("share") else 1
        q = _q([r["lit"][key] * mul for r in recs.values() if key in r["lit"]])
        print(f"  {label:46s}" + "".join(f"{x:7.1f}" for x in q))
    lit = [r for r in recs.values()]
    warmer = sum(1 for r in lit if r["lit"].get("temp_light", 0) > r["lit"].get("temp_shadow", 0) + 1)
    cooler = sum(1 for r in lit if r["lit"].get("temp_light", 0) < r["lit"].get("temp_shadow", 0) - 1)
    print(f"\nlights warmer than shadows: {warmer}   cooler: {cooler}   about equal: {len(lit) - warmer - cooler}")
    sl = sum(1 for r in lit if r["lit"].get("sat_light", 0) < r["lit"].get("sat_shadow", 0))
    print(f"lights LESS saturated than shadows: {sl} of {len(lit)}")
    span = [r["lit"]["v98"] - r["lit"]["v02"] for r in lit]
    print("value span (98th - 2nd):", _q(span))
    # dominant hue families
    dom = {}
    for r in lit:
        h = r["lit"].get("hues")
        if h:
            import paintlib as P
            dom[P.HUE_NAMES[int(np.argmax(h))]] = dom.get(P.HUE_NAMES[int(np.argmax(h))], 0) + 1
    print("dominant hue family:", sorted(dom.items(), key=lambda kv: -kv[1]))
    # lights
    has = [r for r in lit if r["lights"]["tiles"]]
    print(f"\nrooms with static blended layers: {len(has)} of {len(lit)}")
    modes = {}
    for r in has:
        for m in r["lights"]["modes"]:
            modes[m] = modes.get(m, 0) + 1
    print("  rooms using each blend:", modes)
    print("  share of the picture they touch:", _q([r["lights"]["area_share"] * 100 for r in has]))
    print("  mean value change where they touch:", _q([r["lights"].get("value_change_mean") for r in has]))
    print("  rooms with animated blended layers:", sum(1 for r in lit if r["lights"]["animated_tiles"]))
    d = [r["lit"]["v50"] - r["plate"]["v50"] for r in has]
    print("  change to the room's median value:", _q(d))
    # per zone
    zones = {}
    for r in lit:
        zones.setdefault(r["zone"], []).append(r)
    print("\nzone      rooms  v10  v50  v90  s50  warm%  step  hue")
    import paintlib as P
    for z, rs in sorted(zones.items(), key=lambda kv: -len(kv[1])):
        if len(rs) < 6:
            continue
        m = lambda k, rs=rs: float(np.median([r["lit"][k] for r in rs if k in r["lit"]]))
        hs = np.sum([r["lit"]["hues"] for r in rs if "hues" in r["lit"]], axis=0)
        print(f"{z:8s} {len(rs):5d} {m('v10'):5.0f}{m('v50'):5.0f}{m('v90'):5.0f}{m('s50'):5.0f}"
              f"{m('warm_share') * 100:6.0f} {m('step_mean'):5.1f}  {P.HUE_NAMES[int(np.argmax(hs))]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--pattern", default=None)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--fine", action="store_true")
    ap.add_argument("--any-tree", action="store_true")
    a = ap.parse_args()
    if a.summary:
        summary()
    elif a.fine:
        fine()
    else:
        run(a)
