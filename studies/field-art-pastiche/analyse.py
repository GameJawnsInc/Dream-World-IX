#!/usr/bin/env python3
"""Read out/census.json and answer the three census questions. Prints a report; writes out/report.json.

    py studies/field-art-pastiche/analyse.py
"""
import json
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

TWIN_LEVELS = {                 # pitch deg, roll deg, human-height ratio, fov ratio (None = not asked)
    "loose":  (4.0, 2.0, 1.20, None),
    "medium": (2.0, 1.0, 1.10, None),
    "strict": (1.0, 1.0, 1.05, 1.15),
    "rescale": (2.0, 1.0, 2.0, None),          # pitch as medium, but the donor may be up to 2x larger (shrunk to fit)
}


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def q(vals, ps=(10, 25, 50, 75, 90)):
    return [round(float(np.percentile(vals, p)), 2) for p in ps] if len(vals) else []


# --------------------------------------------------------------------------- cameras
def cameras(fields, rep):
    print("\n=== 1. CAMERAS ===")
    rows = []
    for f in fields.values():
        c = f["cams"][0] if f["cams"] else None
        if c and c.get("human_px") and c["on_canvas"] >= 5:
            rows.append((f["folder"], f["zone"], c["pitch"], c["roll"], c["human_px"], c["fov"], f["cam_keys"][0]))
    print(f"fields: {len(fields)}   with a usable camera 0 + walkmesh on canvas: {len(rows)}")
    print(f"cameras per field: {dict(sorted(Counter(len(f['cams']) for f in fields.values()).items()))}")
    P = np.array([r[2] for r in rows]); R = np.array([r[3] for r in rows])
    H = np.array([r[4] for r in rows]); F = np.array([r[5] for r in rows])
    print("pitch deg   p10/25/50/75/90:", q(P))
    print("human px    p10/25/50/75/90:", q(H), " (a 560u person, logical px)")
    print("fov deg     p10/25/50/75/90:", q(F))
    print(f"|roll| > 1 deg: {int((np.abs(R) > 1).sum())} fields   pitch < 0 (looking up): {int((P < 0).sum())}")
    hist, edges = np.histogram(P, bins=[-90, 0, 10, 20, 30, 40, 50, 60, 90])
    print("pitch histogram:", {f"{int(edges[i])}..{int(edges[i+1])}": int(hist[i]) for i in range(len(hist))})
    zones = np.array([r[1] for r in rows]); keys = np.array([r[6] for r in rows])
    nprops = np.array([sum(1 for p in fields[r[0]]["pieces"] if p["prop"]) for r in rows])
    rep["twins"] = {}
    for name, (dp, dr, hs, fs) in TWIN_LEVELS.items():
        ok = (np.abs(P[:, None] - P[None, :]) <= dp) & (np.abs(R[:, None] - R[None, :]) <= dr)
        ratio = H[None, :] / H[:, None]                  # donor (column) size over target (row) size
        if name == "rescale":                            # a donor may be SHRUNK onto the target, never enlarged
            ok &= (ratio >= 0.95) & (ratio <= hs)
        else:
            ok &= (ratio <= hs) & (ratio >= 1.0 / hs)
        if fs:
            fr = F[:, None] / F[None, :]
            ok &= (fr <= fs) & (fr >= 1.0 / fs)
        ok &= keys[:, None] != keys[None, :]             # the same view is a state pair, not a twin
        anyz = ok.sum(axis=1)
        crossm = ok & (zones[:, None] != zones[None, :])
        cross = crossm.sum(axis=1)
        lib = (crossm * nprops[None, :]).sum(axis=1)
        print(f"-- twins [{name}] pitch +-{dp} roll +-{dr} size x{hs}" + (f" fov x{fs}" if fs else ""))
        print(f"   twins per field (any zone)   p10/25/50/75/90: {q(anyz)}   none: {int((anyz == 0).sum())}")
        print(f"   twins in ANOTHER zone        p10/25/50/75/90: {q(cross)}   none: {int((cross == 0).sum())}"
              f"   >=5: {pct(int((cross >= 5).sum()), len(rows))}   >=20: {pct(int((cross >= 20).sum()), len(rows))}")
        print(f"   occluder pieces in those other-zone twins  p10/25/50/75/90: {q(lib)}")
        rep["twins"][name] = {"any": q(anyz), "cross": q(cross), "cross_none": int((cross == 0).sum()),
                              "cross_ge5": int((cross >= 5).sum()), "library": q(lib), "n": len(rows)}
    return rows


# --------------------------------------------------------------------------- state pairs
def _img(folder):
    p = OUT / "comp" / f"{folder}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32) if p.is_file() else None


def _compare(a, b):
    if a is None or b is None or a.shape != b.shape:
        return None
    same = float((np.abs(a - b).max(axis=2) <= 8).mean())
    la, lb = a.mean(axis=2), b.mean(axis=2)
    ga = np.hypot(*np.gradient(la)); gb = np.hypot(*np.gradient(lb))
    struct = float(np.corrcoef(ga.ravel(), gb.ravel())[0, 1]) if ga.std() > 0 and gb.std() > 0 else 0.0
    # how much of B is A under ONE global colour transform (3x3 matrix + bias), least squares
    X = np.concatenate([a.reshape(-1, 3), np.ones((a.shape[0] * a.shape[1], 1), np.float32)], axis=1)
    Y = b.reshape(-1, 3)
    M, *_ = np.linalg.lstsq(X, Y, rcond=None)
    res = Y - X @ M
    r2 = 1.0 - float((res ** 2).sum()) / max(1e-6, float(((Y - Y.mean(axis=0)) ** 2).sum()))
    return {"same": round(same, 3), "struct": round(struct, 3), "colour_r2": round(r2, 3),
            "lum_ratio": round(float(lb.mean() / max(1.0, la.mean())), 3)}


def _kind(m):
    if m is None:
        return "size-differs"
    if m["same"] >= 0.995:
        return "identical"
    if m["same"] >= 0.80:
        return "local-edit"
    if m["struct"] >= 0.70:
        return "regrade" if m["colour_r2"] >= 0.80 else "relit-not-one-grade"
    if m["struct"] >= 0.35:
        return "re-rendered"
    return "re-rendered-heavily"


def state_pairs(fields, rep):
    print("\n=== 3. SAME-VIEW GROUPS (state pairs) ===")
    groups = defaultdict(list)
    for f in fields.values():
        if f["cam_keys"]:
            groups[f["cam_keys"][0]].append(f["folder"])
    multi = [sorted(v) for v in groups.values() if len(v) > 1]
    n_in = sum(len(g) for g in multi)
    print(f"distinct camera-0 views: {len(groups)} over {len(fields)} fields")
    print(f"views shared by 2+ fields: {len(multi)} groups holding {n_in} fields "
          f"(sizes {dict(sorted(Counter(len(g) for g in multi).items()))})")
    kinds, rows = Counter(), []
    for g in multi:
        a = _img(g[0])
        for other in g[1:]:
            m = _compare(a, _img(other))
            k = _kind(m)
            kinds[k] += 1
            rows.append({"a": g[0], "b": other, "kind": k, **(m or {})})
    print("pair kinds (each member vs the group's first):", dict(kinds.most_common()))
    for k in ("regrade", "relit-not-one-grade", "local-edit", "re-rendered", "re-rendered-heavily"):
        ex = [r for r in rows if r["kind"] == k]
        zones = Counter(fields[r["a"]]["zone"] for r in ex)
        print(f"  {k}: {len(ex)} pairs, zones {dict(zones.most_common(12))}")
        for r in ex[:4]:
            print(f"     {r['a']}  vs  {r['b']}   same={r.get('same')} struct={r.get('struct')} "
                  f"colour_r2={r.get('colour_r2')} lum x{r.get('lum_ratio')}")
    rep["state_pairs"] = {"groups": len(multi), "fields": n_in, "kinds": dict(kinds), "rows": rows}
    return multi


# --------------------------------------------------------------------------- pieces
def pieces(fields, rep):
    print("\n=== 2. OCCLUDER PIECES, PLATES, LIGHT LAYERS ===")
    occ, props, light, hidden, anim = [], [], [], [], []
    per_field_props, light_fields, hidden_fields, anim_fields, no_occ = [], 0, 0, 0, 0
    for f in fields.values():
        ps = f["pieces"]
        o = [p for p in ps if p["kind"] == "occluder" and p["active"] and not p["anim"] and p["onscreen"]]
        pr = [p for p in o if p["prop"]]
        li = [p for p in ps if p["kind"] == "light" and p["onscreen"]]
        hi = [p for p in ps if p["kind"] != "light" and not p["active"] and not p["anim"]]
        an = [p for p in ps if p["anim"]]
        occ += o; props += pr; light += li; hidden += hi; anim += an
        per_field_props.append(len(pr))
        light_fields += bool(li); hidden_fields += bool(hi); anim_fields += bool(an); no_occ += not o
    n = len(fields)
    print(f"occluder pieces (shown, static, on canvas): {len(occ)}   prop-like (2+ tiles, <=25% of canvas): {len(props)}")
    print(f"props per field p10/25/50/75/90: {q(per_field_props)}   fields with no occluder at all: {no_occ} ({pct(no_occ, n)})")
    sizes = np.array([p["tiles"] for p in props])
    print("prop size in tiles p10/25/50/75/90:", q(sizes),
          f"  2-4 tiles: {pct(int((sizes <= 4).sum()), len(sizes))}  5-24: {pct(int(((sizes > 4) & (sizes <= 24)).sum()), len(sizes))}"
          f"  25+: {pct(int((sizes > 24).sum()), len(sizes))}")
    def _free(f, p):
        w, h = f["cams"][p["cam"]]["range"]
        b = p["bbox"]
        return b[0] > 0 and b[1] > 0 and b[2] < w and b[3] < h
    free = sum(1 for f in fields.values() for p in f["pieces"] if p["prop"] and _free(f, p))
    print(f"props clear of every canvas edge (not a frame-edge foreground): {free} ({pct(free, len(props))})")
    rep_free = free
    fill = np.array([(p["opaque_px"] or 0) / (p["tiles"] * 256.0) for p in props])
    cut = int((fill < 0.85).sum())
    print(f"props cut to an outline (under 85% of their tile area is opaque): {cut} ({pct(cut, len(props))});"
          f" the rest are blocks of whole tiles")
    both = sum(1 for f in fields.values() for p in f["pieces"]
               if p["prop"] and _free(f, p) and (p["opaque_px"] or 0) / (p["tiles"] * 256.0) < 0.85 and p["tiles"] >= 4)
    print(f"props that are outlined AND clear of the frame AND 4+ tiles (object candidates): {both}")
    rep_cut, rep_both = cut, both
    # what is behind a prop
    px = np.array([p["opaque_px"] or 0 for p in props], float)
    cov = np.array([p["under_cov"] or 0.0 for p in props])
    wcov = float((px * cov).sum() / max(1.0, px.sum()))
    print(f"art hidden behind props, by area: {100 * wcov:.1f}% of prop pixels have ANY static art behind them")
    print(f"props with >=90% of their area backed: {pct(int((cov >= 0.9).sum()), len(props))}   "
          f"with <=10% backed: {pct(int((cov <= 0.1).sum()), len(props))}")
    backed = [p for p in props if (p["under_cov"] or 0) >= 0.9]
    if backed:
        same = np.array([p["under_same"] or 0.0 for p in backed])
        print(f"   of the well-backed props: backing is a COPY of the prop (>=90% identical px) in "
              f"{pct(int((same >= 0.9).sum()), len(backed))}, a different picture (<=50% identical) in "
              f"{pct(int((same <= 0.5).sum()), len(backed))}")
    print(f"light / shadow layers: {len(light)} pieces in {light_fields} fields ({pct(light_fields, n)})")
    print(f"hidden-at-load static overlays (state alternates): {len(hidden)} pieces in {hidden_fields} fields ({pct(hidden_fields, n)})")
    print(f"animated overlays: {len(anim)} pieces in {anim_fields} fields ({pct(anim_fields, n)})")
    rep["pieces"] = {"occluders": len(occ), "props": len(props), "props_clear_of_edge": rep_free, "props_outlined": rep_cut, "object_candidates": rep_both, "props_per_field": q(per_field_props),
                     "backed_area_frac": round(wcov, 4), "backed_ge90": int((cov >= 0.9).sum()),
                     "backed_le10": int((cov <= 0.1).sum()), "light_fields": light_fields,
                     "hidden_fields": hidden_fields, "anim_fields": anim_fields, "no_occluder_fields": no_occ}


# --------------------------------------------------------------------------- tile reuse
def tiles(fields, rep):
    """Does the game itself reuse pictures between fields? Tiles are matched by a tolerant 4x4-mean
    fingerprint (every one of 48 numbers within TOL), candidates found through a KD-tree on 8
    principal components. Only GRID-ALIGNED reuse is visible: a picture reused at an offset that is
    not a multiple of 16 px is cut into different tiles and this test cannot see it."""
    from scipy.spatial import cKDTree
    TOL, MIN_STD = 5, 12
    print("\n=== 4. THE SAME PICTURE IN TWO FIELDS (tolerant tile match) ===")
    with open(OUT / "tiles.pkl", "rb") as fh:
        desc = pickle.load(fh)
    names = sorted(desc)
    D = np.concatenate([desc[n] for n in names]).astype(np.float32)
    owner = np.concatenate([np.full(len(desc[n]), i, np.int32) for i, n in enumerate(names)])
    keep = D.std(axis=1) >= MIN_STD
    n_all = len(D)
    D, owner = D[keep], owner[keep]
    print(f"opaque tiles: {n_all}   textured (kept): {len(D)}")
    rng = np.random.default_rng(0)
    sub = D[rng.choice(len(D), min(60000, len(D)), replace=False)]
    mu = sub.mean(axis=0)
    _u, _s, vt = np.linalg.svd(sub - mu, full_matrices=False)
    Pc = (D - mu) @ vt[:8].T
    pairs = cKDTree(Pc).query_pairs(r=TOL * 48 ** 0.5 * 0.6, output_type="ndarray")
    i, j = pairs[:, 0], pairs[:, 1]
    cross = owner[i] != owner[j]
    i, j = i[cross], j[cross]
    ok = np.zeros(len(i), bool)
    for a in range(0, len(i), 2_000_000):
        sl = slice(a, a + 2_000_000)
        ok[sl] = np.abs(D[i[sl]] - D[j[sl]]).max(axis=1) <= TOL
    i, j = i[ok], j[ok]
    print(f"candidate pairs: {len(pairs)}   cross-field and verified: {len(i)}")
    matched = np.zeros(len(D), bool); matched[i] = True; matched[j] = True
    print(f"textured tiles whose picture also appears in another field: {int(matched.sum())} ({pct(int(matched.sum()), len(D))})")
    fa, fb = np.minimum(owner[i], owner[j]), np.maximum(owner[i], owner[j])
    ta = np.where(owner[i] <= owner[j], i, j); tb = np.where(owner[i] <= owner[j], j, i)
    k = fa.astype(np.int64) * len(names) + fb
    ua = np.unique(np.stack([k, ta]), axis=1)[0]; ub = np.unique(np.stack([k, tb]), axis=1)[0]
    ca, cb = Counter(ua.tolist()), Counter(ub.tolist())
    share = {kk: min(ca[kk], cb[kk]) for kk in ca}
    ntex = Counter(owner.tolist())
    key = {f["folder"]: set(f["cam_keys"]) for f in fields.values()}
    rows = []
    for kk, c in share.items():
        a, b = names[kk // len(names)], names[kk % len(names)]
        frac = c / max(1, min(ntex[kk // len(names)], ntex[kk % len(names)]))
        rows.append((a, b, c, round(frac, 3), bool(key[a] & key[b]), fields[a]["zone"] == fields[b]["zone"]))
    big = [r for r in rows if r[2] >= 20]
    sv = [r for r in big if r[4]]; dv = [r for r in big if not r[4]]
    dvz = [r for r in dv if not r[5]]
    print(f"field pairs sharing 20+ tiles: {len(big)}   same view: {len(sv)}   DIFFERENT view, same zone: {len(dv) - len(dvz)}"
          f"   different view AND zone: {len(dvz)}")
    print("  positive control (rooms already known to be one view with small edits):")
    for a, b in (("fbg_n00_tshp_map001_th_cgr_0", "fbg_n00_tshp_map002_th_cgr_1"),
                 ("fbg_n11_ldbm_map191_lb_asd_0", "fbg_n11_ldbm_map191a_lb_asd_1")):
        hit = [r for r in rows if {r[0], r[1]} == {a, b}]
        print(f"     {a} | {b}: " + (f"{hit[0][2]} tiles, {100 * hit[0][3]:.0f}% of the smaller field" if hit else "NO MATCH"))
    print("  top different-view pairs:")
    for r in sorted(dv, key=lambda r: -r[2])[:14]:
        print(f"     {r[2]:5d} tiles ({100 * r[3]:.0f}%)  {r[0]}  |  {r[1]}" + ("" if r[5] else "   [different zone]"))
    rep["tiles"] = {"textured": int(len(D)), "matched_elsewhere": int(matched.sum()), "pairs20": len(big),
                    "pairs20_same_view": len(sv), "pairs20_diff_view": len(dv), "pairs20_diff_view_zone": len(dvz),
                    "top_diff_view": [list(r) for r in sorted(dv, key=lambda r: -r[2])[:60]]}


def main():
    d = json.loads((OUT / "census.json").read_text(encoding="utf-8"))
    fields = d["fields"]
    rep = {"n_fields": len(fields), "errors": len(d["errors"])}
    cameras(fields, rep)
    pieces(fields, rep)
    state_pairs(fields, rep)
    tiles(fields, rep)
    (OUT / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
