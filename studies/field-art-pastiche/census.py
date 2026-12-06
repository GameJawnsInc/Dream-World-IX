#!/usr/bin/env python3
"""The field-art census: every real field's cameras, occluder pieces, light layers and tile hashes.

    py studies/field-art-pastiche/census.py [--jobs 6] [--pattern alxt]

Writes (all under the gitignored out/, regenerated from the user's own install):
    out/census.json          one record per field folder
    out/tiles.pkl            {folder: (n, 48) uint8 tile fingerprints}
    out/comp/<folder>.png    the room as it loads, logical resolution, one per camera
Read the result with analyse.py.
"""
import argparse
import json
import pickle
import sys
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ff9mapkit"))
sys.path.insert(0, str(HERE))


def _one(folder):
    import censuslib as L
    f = L.load_field(folder, pixels=True)
    rec = {k: f[k] for k in ("folder", "area", "mapid", "zone", "atlas_size", "ts", "n_sprites")}
    rec["n_overlays"] = len(f["overlays"])
    rec["n_hidden"] = len(f["overlays"]) - len(f["visible"])
    rec["n_anim_overlays"] = len(f["anim"])
    rec["n_anims"] = f["header"].animCount
    rec["n_lights"] = f["header"].lightCount
    rec["has_walkmesh"] = f["samples"] is not None
    rec["cams"] = f["camdesc"]
    rec["cam_keys"] = [repr(L.cam_key(c)) for c in f["cams"]]
    ps = L.pieces(f)
    for p in ps:
        p.pop("_tiles")
    rec["pieces"] = ps
    comp = HERE / "out" / "comp"
    for ci in range(len(f["cams"])):
        w, h = f["canvas"][ci]
        if w > 0 and h > 0:
            L.composite(f, cam=ci).save(comp / (folder + ("" if ci == 0 else f"_cam{ci}") + ".png"))
    return rec, L.tile_descriptors(f)


def _bundle(folders):
    out = []
    for folder in folders:
        try:
            rec, hashes = _one(folder)
            out.append((folder, rec, hashes, None))
        except Exception:                               # noqa: BLE001 - one odd field must not end the census
            out.append((folder, None, None, traceback.format_exc(limit=3)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--pattern", default=None)
    a = ap.parse_args()
    import ff9mapkit.extract as X
    assert "worktrees" in X.__file__ or "--any-tree" in sys.argv, X.__file__
    index = X.build_field_index(verbose=False)
    by_bundle = {}
    for folder, _area, _mapid in X.list_fields(a.pattern):
        by_bundle.setdefault(index[folder], []).append(folder)
    (HERE / "out" / "comp").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    recs, hashes, errors, done = {}, {}, {}, 0
    total = sum(len(v) for v in by_bundle.values())
    with Pool(a.jobs) as pool:
        for chunk in pool.imap_unordered(_bundle, by_bundle.values()):
            for folder, rec, hs, err in chunk:
                done += 1
                if err:
                    errors[folder] = err
                else:
                    recs[folder], hashes[folder] = rec, hs
            print(f"  {done}/{total}  {time.time() - t0:.0f}s  errors={len(errors)}", flush=True)
    (HERE / "out" / "census.json").write_text(
        json.dumps({"fields": recs, "errors": errors}, indent=0), encoding="utf-8")
    with open(HERE / "out" / "tiles.pkl", "wb") as fh:
        pickle.dump(hashes, fh)
    print(f"done: {len(recs)} fields, {len(errors)} errors, {time.time() - t0:.0f}s")
    for k, v in list(errors.items())[:10]:
        print("ERR", k, v.strip().splitlines()[-1])


if __name__ == "__main__":
    main()
