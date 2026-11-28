"""THE CARRY GATE (studies/walkmesh-attrs, rung 1, offline): every stock field walkmesh through the editable OBJ round
trip (and harder edits), rebuilt by bgi.build, then build._carry_tri_attributes -- does every triangle get its donor's
attribute byte back, and is a triangle it cannot place left UNRESOLVED rather than given a wrong byte?

Variants (judged triangle by triangle against the donor):
  identity   -- the unedited re-export (what an untouched --editable fork builds)
  nocarry    -- the same, carry OFF (must FAIL: proves the gate can see a loss)
  renumber   -- vertices shuffled + faces rewritten (a tool that re-indexes: vset matches become coincidences)
  nudge      -- every vertex moved by a small deterministic offset (a reshape that moves geometry)
  unnamed    -- floor names stripped (an OBJ that lost `o floor_<N>`)
  shift      -- the donor floor with the most door-strip (else alt-footstep) triangles moved 250u in -z, its name and
                indices kept (a strip pulled in with its wall: review finding #0). Judged by face index.
  dropfloor  -- donor floor 0 deleted with its vertices and every later vertex renumbered, names kept (Blender's delete:
                index coincidences, incl. onto a stacked floor -- review finding #2). Judged by position.
WRONG = a resolved triangle whose byte differs from its donor's -- must be 0 everywhere but `nocarry`. UNRESOLVED
triangles keep the default and are reported (the build warns). Single process. READ-ONLY on the install.
Run from <checkout>/ff9mapkit:  py ../studies/walkmesh-attrs/carry_gate.py
"""
from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import UnityPy

sys.path.insert(0, os.getcwd())
import ff9mapkit as _pkg
_HERE = Path(__file__).resolve().parents[2] / "ff9mapkit" / "ff9mapkit"   # THIS checkout's package
assert Path(_pkg.__file__).resolve().parent == _HERE, (_pkg.__file__, _HERE)   # run from <checkout>/ff9mapkit
from ff9mapkit import build as BLD
from ff9mapkit.extract import _raw_bytes, _world_walkmesh_obj_text
from ff9mapkit.scene import bgi as B

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SA = GAME / "StreamingAssets"
OUT = Path(__file__).resolve().parent / "carry_gate.json"
index = json.loads((SA / ".ff9mapkit-field-index.json").read_text(encoding="utf-8"))
MEANINGFUL = BLD.TRI_ATTR_STEP2 | BLD.TRI_ATTR_CPC | BLD.TRI_ATTR_NPC


def split(txt):
    lines = txt.splitlines()
    return [ln for ln in lines if ln.startswith("v ")], [ln for ln in lines if not ln.startswith(("v ", "#"))]


def obj_variant(wm, kind, rng):
    """(obj text, judge-by) -- judge-by is "pos" (world vertex positions) or "vset" (face vertex indices)."""
    txt = _world_walkmesh_obj_text(wm)
    if kind in ("identity", "nocarry"):
        return txt, "pos"
    vs, rest = split(txt)
    if kind == "unnamed":
        return "\n".join(vs + [ln for ln in rest if not ln.startswith("o ")]) + "\n", "pos"
    if kind == "nudge":
        out = []
        for i, ln in enumerate(vs):
            _, x, y, z = ln.split()
            out.append(f"v {int(x) + (i % 7) - 3} {y} {int(z) + (i % 5) - 2}")
        return "\n".join(out + rest) + "\n", "vset"
    if kind == "renumber":
        perm = list(range(len(vs)))
        rng.shuffle(perm)                       # new index of old vertex i = perm[i]
        newv = [None] * len(vs)
        for i, p in enumerate(perm):
            newv[p] = vs[i]
        out = list(newv)
        for ln in rest:
            out.append("f " + " ".join(str(perm[int(t) - 1] + 1) for t in ln.split()[1:]) if ln.startswith("f ") else ln)
        return "\n".join(out) + "\n", "pos"
    if kind == "shift":
        attrs = [BLD.tri_attr(t.tri_flags) for t in wm.tris]
        by_floor = defaultdict(lambda: [0, 0])
        for t, a in zip(wm.tris, attrs):
            by_floor[t.floor_ndx][0] += bool(a & BLD.TRI_ATTR_CPC)
            by_floor[t.floor_ndx][1] += bool(a & BLD.TRI_ATTR_STEP2)
        if len(by_floor) < 2:
            return None, None
        target = max(by_floor, key=lambda f: (by_floor[f][0], by_floor[f][1]))
        if by_floor[target] == [0, 0]:
            return None, None
        moved = {v for t in wm.tris if t.floor_ndx == target for v in t.vtx}
        out = []
        for i, ln in enumerate(vs):
            _, x, y, z = ln.split()
            out.append(f"v {x} {y} {int(z) - 250}" if i in moved else ln)
        return "\n".join(out + rest) + "\n", "vset"
    if kind == "dropfloor":
        floors = sorted({t.floor_ndx for t in wm.tris})
        if len(floors) < 2:
            return None, None
        drop = floors[0]
        keep_v = sorted({v for t in wm.tris if t.floor_ndx != drop for v in t.vtx})
        remap = {old: new for new, old in enumerate(keep_v)}
        out = [vs[i] for i in keep_v]
        cur = None
        for ln in rest:
            if ln.startswith("o "):
                cur = int(ln.split("_")[-1])
                if cur != drop:
                    out.append(ln)
            elif ln.startswith("f ") and cur != drop:
                out.append("f " + " ".join(str(remap[int(t) - 1] + 1) for t in ln.split()[1:]))
        return "\n".join(out) + "\n", "pos"
    raise ValueError(kind)


def judge(wm, kind, rng, tmp):
    txt, by = obj_variant(wm, kind, rng)
    if txt is None:
        return None
    p = Path(tmp) / f"{kind}.obj"
    p.write_text(txt, encoding="utf-8")
    verts, faces, fids = B.load_obj_floors(str(p))
    mesh = B.build(verts, faces, floor_ids=fids)
    trace: list = []
    st = None
    if kind != "nocarry":
        st = BLD._carry_tri_attributes(mesh, wm, *BLD._obj_donor_floors(p), trace=trace)
    if by == "pos":
        dw, mw = wm.world_verts(), mesh.world_verts()
        key_d = [frozenset(tuple(round(c) for c in dw[i]) for i in t.vtx) for t in wm.tris]
        key_m = [frozenset(tuple(round(c) for c in mw[i]) for i in t.vtx) for t in mesh.tris]
    else:
        key_d = [frozenset(int(i) for i in t.vtx) for t in wm.tris]
        key_m = [frozenset(int(i) for i in t.vtx) for t in mesh.tris]
    want = {k: BLD.tri_attr(t.tri_flags) for k, t in zip(key_d, wm.tris)}
    wrong = unres = bad = mwrong = 0
    for u, (k, t) in enumerate(zip(key_m, mesh.tris)):
        got, exp = BLD.tri_attr(t.tri_flags), want.get(k)
        how = trace[u] if u < len(trace) else ("floor" if kind != "nocarry" else "off")
        if exp is None:
            continue                                   # a face the variant made (none today)
        if got != exp:
            bad += 1
            if how is None:
                unres += 1
            else:
                wrong += 1
                mwrong += bool((got | exp) & MEANINGFUL)
    lowbad = sum(1 for t in mesh.tris if (t.tri_flags & 0xFF) != 0x01)
    return bad, wrong, mwrong, unres, lowbad, len(mesh.tris), st


KINDS = ("identity", "nocarry", "renumber", "nudge", "unnamed", "shift", "dropfloor")
res = {k: {"fields": 0, "fields_exact": 0, "bad": 0, "wrong": 0, "meaningful_wrong": 0, "unresolved_mismatch": 0,
           "low_bad": 0, "tris": 0, "how": Counter(), "worst": []} for k in KINDS}
errors = {}
by_bundle = defaultdict(list)
for folder, bn in index.items():
    by_bundle[bn].append(folder)
with tempfile.TemporaryDirectory() as tmp:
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
                continue
            try:
                wm = B.BgiWalkmesh.from_bytes(bytes(_raw_bytes(env.container[keys[folder]].read())))
            except Exception as e:  # noqa: BLE001
                errors[folder] = repr(e)
                continue
            rng = random.Random(folder)
            for kind in KINDS:
                try:
                    out = judge(wm, kind, rng, tmp)
                except Exception as e:  # noqa: BLE001
                    errors[f"{folder}:{kind}"] = repr(e)
                    continue
                if out is None:
                    continue
                bad, wrong, mwrong, unres, lowbad, n, st = out
                r = res[kind]
                r["fields"] += 1
                r["fields_exact"] += bad == 0
                r["bad"] += bad
                r["wrong"] += wrong
                r["meaningful_wrong"] += mwrong
                r["unresolved_mismatch"] += unres
                r["low_bad"] += lowbad
                r["tris"] += n
                if st:
                    for h in ("floor", "face", "position", "unresolved"):
                        r["how"][h] += st[h]
                if wrong:
                    r["worst"].append((wrong, folder))
for k in KINDS:
    res[k]["worst"] = sorted(res[k]["worst"], reverse=True)[:10]
    res[k]["how"] = dict(res[k]["how"])
OUT.write_text(json.dumps({"results": res, "errors": errors}, indent=1), encoding="utf-8")
for k in KINDS:
    r = res[k]
    print(f"{k:9} fields exact {r['fields_exact']}/{r['fields']}  WRONG {r['wrong']} (meaningful {r['meaningful_wrong']})"
          f"  unresolved-mismatch {r['unresolved_mismatch']}  low-byte bad {r['low_bad']}  of {r['tris']} tris"
          f"  how {r['how']}  worst {r['worst'][:4]}")
print("errors:", len(errors), list(errors.items())[:5])
