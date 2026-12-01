"""STOCK CENSUS of walkmesh triangle attributes over every real FF9 field .bgi in the install (board item #3).

READ-ONLY (reads p0data*.bin + the kit's existing index/cache files; writes ONLY next to this script).
Single process, no multiprocessing. Run from the worktree's ff9mapkit/ dir:
    py <this file>
Writes stock_tri_census.json next to this script.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

import UnityPy

sys.path.insert(0, os.getcwd())
import ff9mapkit as _pkg
_HERE = Path(__file__).resolve().parents[2] / "ff9mapkit" / "ff9mapkit"   # THIS checkout's package
assert Path(_pkg.__file__).resolve().parent == _HERE, (_pkg.__file__, _HERE)   # run from <checkout>/ff9mapkit
from ff9mapkit.scene import bgi as B
from ff9mapkit._fieldtable import FIELD_BY_ID
from ff9mapkit import eventscan
from ff9mapkit.extract import _raw_bytes, _pt_in_quad

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SA = GAME / "StreamingAssets"
OUT = Path(__file__).resolve().parent / "stock_tri_census.json"
REPO = Path.cwd().parent

index = json.loads((SA / ".ff9mapkit-field-index.json").read_text(encoding="utf-8"))
events_bundle = (SA / ".ff9mapkit-events-bundle.txt").read_text(encoding="utf-8").strip()

names = {}
for line in (REPO / "reference" / "field-manifest.tsv").read_text(encoding="utf-8", errors="replace").splitlines():
    p = line.split("\t")
    if len(p) >= 3 and p[1].isdigit():
        names.setdefault(int(p[1]), p[2])

folder_ids = defaultdict(list)
id_evt = {}
for fid, (fbg, evt) in FIELD_BY_ID.items():
    folder_ids[fbg].append(int(fid))
    id_evt[int(fid)] = evt

CPC, NPC, STEP1, STEP2 = 0x8000, 0x4000, 0x2000, 0x1000

flag_tris, lo_tris, hi_tris, hibit_tris = Counter(), Counter(), Counter(), Counter()
flag_folders, lo_folders, hi_folders, hibit_folders = (defaultdict(set) for _ in range(4))
tri_data_c, tri_data_folders = Counter(), defaultdict(set)
theta_x_c, theta_z_c = Counter(), Counter()
theta_nz_tris, theta_nz_folders = 0, set()
normal_sloped = Counter()
normal_pos_folders = set()
d_nz = Counter()                     # (normal>=0, d!=0) -> tris
edge_flags_c, edge_flags_folders = Counter(), defaultdict(set)
floor_flags_c = Counter()
anm_info = {}
roundtrip = {}
total_tris = 0
per = {}
errors = {}


def components(nodes, tris):
    seen, comps = {}, []
    for s in sorted(nodes):
        if s in seen:
            continue
        cid = len(comps)
        q = deque([s]); seen[s] = cid; members = []
        while q:
            t = q.popleft(); members.append(t)
            for n in tris[t].nbr:
                if n >= 0 and n in nodes and n not in seen:
                    seen[n] = cid; q.append(n)
        comps.append(members)
    return comps, seen


def strip_geo(tris, mask):
    nt = len(tris)
    strip = {ti for ti, t in enumerate(tris) if t.tri_flags & mask}
    if not strip:
        return None
    nonstrip = set(range(nt)) - strip
    scomps, _ = components(strip, tris)
    ncomps, nseen = components(nonstrip, tris)
    allcomps, _ = components(set(range(nt)), tris)
    kinds = Counter()
    for c in scomps:
        regs = {nseen[n] for ti in c for n in tris[ti].nbr if n >= 0 and n in nonstrip}
        kinds[min(len(regs), 2)] += 1
    return {
        "n": len(strip),
        "with_boundary_edge": sum(1 for ti in strip if -1 in tris[ti].nbr),
        "touch_nonstrip": sum(1 for ti in strip if any(n >= 0 and n in nonstrip for n in tris[ti].nbr)),
        "strip_components": len(scomps),
        "comp_sizes": sorted(len(c) for c in scomps),
        "comp_borders_0_1_2plus": [kinds[0], kinds[1], kinds[2]],
        "nonstrip_components": len(ncomps),
        "all_components": len(allcomps),
        "strip_ids": sorted(strip),
    }


by_bundle = defaultdict(list)
for folder, bn in index.items():
    by_bundle[bn].append(folder)

centroids = {}
for bn in sorted(by_bundle):
    print(f"loading {bn} ({len(by_bundle[bn])} folders)...", flush=True)
    env = UnityPy.load(str(SA / bn))
    want = set(by_bundle[bn])
    keys = {}
    for k in env.container:
        kl = k.lower()
        if "fieldmaps/" in kl and kl.endswith(".bgi.bytes"):
            fo = kl.split("fieldmaps/", 1)[1].split("/", 1)[0]
            if fo in want:
                keys[fo] = k
    for folder in sorted(want):
        if folder not in keys:
            errors[folder] = "no .bgi"; continue
        try:
            data = bytes(_raw_bytes(env.container[keys[folder]].read()))
            wm = B.BgiWalkmesh.from_bytes(data)
        except Exception as e:  # noqa
            errors[folder] = repr(e); continue
        try:
            rb = wm.to_bytes()
            if rb != data:
                first = next((i for i in range(min(len(rb), len(data))) if rb[i] != data[i]), min(len(rb), len(data)))
                # is the mismatch only in trailing bytes beyond the round-trip length?
                roundtrip[folder] = {"len_in": len(data), "len_out": len(rb), "first_diff": first,
                                     "prefix_equal": data[:len(rb)] == rb}
        except Exception as e:  # noqa
            roundtrip[folder] = {"exc": repr(e)}
        tris = wm.tris; nt = len(tris); total_tris += nt
        wv = wm.world_verts()
        centroids[folder] = [((wv[t.vtx[0]][0] + wv[t.vtx[1]][0] + wv[t.vtx[2]][0]) / 3,
                              (wv[t.vtx[0]][2] + wv[t.vtx[1]][2] + wv[t.vtx[2]][2]) / 3) for t in tris]
        fc = Counter()
        for t in tris:
            f = t.tri_flags; fc[f] += 1
            flag_tris[f] += 1; flag_folders[f].add(folder)
            lo, hi = f & 0xFF, f >> 8
            lo_tris[lo] += 1; lo_folders[lo].add(folder)
            hi_tris[hi] += 1; hi_folders[hi].add(folder)
            for b in range(8):
                if hi & (1 << b):
                    hibit_tris[1 << b] += 1; hibit_folders[1 << b].add(folder)
            tri_data_c[t.tri_data] += 1; tri_data_folders[t.tri_data].add(folder)
            if t.theta_x or t.theta_z:
                theta_nz_tris += 1; theta_nz_folders.add(folder)
            theta_x_c[t.theta_x] += 1; theta_z_c[t.theta_z] += 1
            sloped = len({wv[v][1] for v in t.vtx}) > 1
            normal_sloped[(t.normal_ndx >= 0, sloped, bool(t.theta_x or t.theta_z))] += 1
            if t.normal_ndx >= 0:
                normal_pos_folders.add(folder)
            d_nz[(t.normal_ndx >= 0, t.d != 0)] += 1
        for e in wm.edges:
            edge_flags_c[e.flags] += 1; edge_flags_folders[e.flags].add(folder)
        for fl in wm.floors:
            floor_flags_c[fl.flags] += 1
        if wm.anms:
            frame_tris = set()
            for a in wm.anms:
                for (_ff, _v, idxs) in a.frames:
                    frame_tris.update(idxs)
            lo_not1 = {ti for ti, t in enumerate(tris) if (t.tri_flags & 0xFF) != 1}
            lo_vals_frame = Counter(hex(tris[ti].tri_flags) for ti in frame_tris if 0 <= ti < nt)
            anm_info[folder] = {"anms": len(wm.anms), "frames": sum(len(a.frames) for a in wm.anms),
                                "frame_tris": len(frame_tris), "lo_not1": len(lo_not1),
                                "lo_not1_subset_of_frame_tris": lo_not1 <= frame_tris,
                                "frame_tri_flags": dict(lo_vals_frame)}

        floors_mixed = 0; step2_mixed = 0; step2_whole = 0; cpc_floor_mixed = 0
        for fl in wm.floors:
            ts = [ti for ti in fl.tri_ndx_list if 0 <= ti < nt]
            vals = {tris[ti].tri_flags for ti in ts}
            floors_mixed += len(vals) > 1
            s2 = {bool(tris[ti].tri_flags & STEP2) for ti in ts}
            step2_mixed += len(s2) > 1
            step2_whole += s2 == {True}
            cp = {bool(tris[ti].tri_flags & CPC) for ti in ts}
            cpc_floor_mixed += len(cp) > 1
        per[folder] = {
            "ids": sorted(folder_ids.get(folder, [])),
            "n_tris": nt, "n_floors": len(wm.floors),
            "flags": {hex(k): v for k, v in sorted(fc.items())},
            "step2": sum(v for k, v in fc.items() if k & STEP2),
            "step1": sum(v for k, v in fc.items() if k & STEP1),
            "cpc": sum(v for k, v in fc.items() if k & CPC),
            "npc": sum(v for k, v in fc.items() if k & NPC),
            "floors_mixed": floors_mixed, "step2_mixed_floors": step2_mixed, "step2_whole_floors": step2_whole,
            "cpc_mixed_floors": cpc_floor_mixed,
            "base_boundary_tris": sum(1 for t in tris if -1 in t.nbr),
            "cpc_geo": strip_geo(tris, CPC), "npc_geo": strip_geo(tris, NPC),
            "n_normals": len(wm.normals), "normal_pos": sum(1 for t in tris if t.normal_ndx >= 0),
            "n_anms": len(wm.anms),
        }
    del env

print(f"loading events bundle {events_bundle} ...", flush=True)
env = UnityPy.load(str(SA / events_bundle))
eb_by_evt = {}
for k, obj in env.container.items():
    kl = k.lower()
    if "eventbinary/field/us/" in kl:
        eb_by_evt[kl.rsplit("/", 1)[-1].split(".eb")[0]] = obj
print("us eb count", len(eb_by_evt))
for f, r in per.items():
    if not (r["cpc"] or r["npc"]):
        continue
    zones = []
    for fid in r["ids"]:
        obj = eb_by_evt.get(id_evt.get(fid, "").lower())
        if obj is None:
            continue
        try:
            zones += eventscan.scan_region_zones(_raw_bytes(obj.read()))
        except Exception:
            pass
    r["n_zones"] = len(zones)
    cen = centroids[f]
    inz = [any(_pt_in_quad(x, z, q) for q in zones) for (x, z) in cen]
    r["all_in_region"] = sum(inz)
    for key in ("cpc_geo", "npc_geo"):
        g = r[key]
        if g:
            g["in_any_region"] = sum(1 for ti in g["strip_ids"] if inz[ti])

summary = {
    "folders": len(per), "field_ids_covered": sum(len(r["ids"]) for r in per.values()),
    "errors": errors, "roundtrip_mismatch": len(roundtrip),
    "roundtrip_prefix_equal": sum(1 for v in roundtrip.values() if v.get("prefix_equal")),
    "roundtrip_sample": dict(list(roundtrip.items())[:5]),
    "total_tris": total_tris,
    "flag_hist": {hex(k): [v, len(flag_folders[k])] for k, v in flag_tris.most_common()},
    "lo_hist": {hex(k): [v, len(lo_folders[k])] for k, v in lo_tris.most_common()},
    "hi_hist": {hex(k): [v, len(hi_folders[k])] for k, v in hi_tris.most_common()},
    "hibit_hist": {hex(k): [v, len(hibit_folders[k])] for k, v in hibit_tris.most_common()},
    "flag_folder_lists_small": {hex(k): sorted(v) for k, v in flag_folders.items() if len(v) <= 40},
    "tri_data": {str(k): [v, len(tri_data_folders[k])] for k, v in tri_data_c.most_common(20)},
    "theta_nz_tris": theta_nz_tris, "theta_nz_folders": len(theta_nz_folders),
    "theta_x_distinct": len(theta_x_c), "theta_z_distinct": len(theta_z_c),
    "theta_x_minmax": [min(theta_x_c), max(theta_x_c)], "theta_z_minmax": [min(theta_z_c), max(theta_z_c)],
    "normal_sloped_theta": {f"normal={a},sloped={b},theta={c}": v for (a, b, c), v in normal_sloped.items()},
    "normal_pos_folders": len(normal_pos_folders),
    "d_by_normal": {f"normal={a},d_nz={b}": v for (a, b), v in d_nz.items()},
    "edge_flags": {hex(k): [v, len(edge_flags_folders[k])] for k, v in edge_flags_c.most_common()},
    "floor_flags": {hex(k): v for k, v in floor_flags_c.most_common()},
    "anm_info": anm_info,
}
OUT.write_text(json.dumps({"summary": summary, "per": per, "names": {str(k): v for k, v in names.items()},
                           "roundtrip": roundtrip}, indent=1), encoding="utf-8")
print("wrote", OUT)
