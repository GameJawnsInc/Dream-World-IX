"""THE CARRY GATE (studies/walkmesh-attrs, rung 1, offline): every stock field walkmesh through the editable OBJ round trip, rebuilt by
bgi.build, then build._carry_tri_attributes -- does every triangle get its donor's attribute byte back?

Variants (each judged triangle by triangle against the donor, matched by vertex POSITIONS so renumbering is fair):
  identity  -- the unedited re-export (what an untouched --editable fork builds)
  nocarry   -- the same, carry OFF (must FAIL: proves the gate can see a loss)
  renumber  -- vertices shuffled + faces rewritten (a tool that re-indexes: vset matches become coincidences)
  nudge     -- every vertex moved by a small deterministic offset (a reshape that moves geometry)
  unnamed   -- floor names stripped (an OBJ that lost `o floor_<N>`)
Single process. READ-ONLY on the install. Run from the worktree's ff9mapkit/ dir:  py <this file>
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


def obj_variant(wm, kind, rng):
    txt = _world_walkmesh_obj_text(wm)
    if kind in ("identity", "nocarry"):
        return txt
    lines = txt.splitlines()
    vs = [ln for ln in lines if ln.startswith("v ")]
    rest = [ln for ln in lines if not ln.startswith("v ") and not ln.startswith("#")]
    if kind == "unnamed":
        return "\n".join(vs + [ln for ln in rest if not ln.startswith("o ")]) + "\n"
    if kind == "nudge":
        out = []
        for i, ln in enumerate(vs):
            _, x, y, z = ln.split()
            out.append(f"v {int(x) + (i % 7) - 3} {y} {int(z) + (i % 5) - 2}")
        return "\n".join(out + rest) + "\n"
    if kind == "renumber":
        perm = list(range(len(vs)))
        rng.shuffle(perm)                       # new index of old vertex i = perm[i]
        newv = [None] * len(vs)
        for i, p in enumerate(perm):
            newv[p] = vs[i]
        out = list(newv)
        for ln in rest:
            if ln.startswith("f "):
                ids = [perm[int(t) - 1] + 1 for t in ln.split()[1:]]
                out.append("f " + " ".join(map(str, ids)))
            else:
                out.append(ln)
        return "\n".join(out) + "\n"
    raise ValueError(kind)


def pos_key(verts, tri):
    return frozenset(tuple(round(c) for c in verts[i]) for i in tri.vtx)


def judge(wm, kind, rng, tmp):
    txt = obj_variant(wm, kind, rng)
    p = Path(tmp) / f"{kind}.obj"
    p.write_text(txt, encoding="utf-8")
    verts, faces, fids = B.load_obj_floors(str(p))
    mesh = B.build(verts, faces, floor_ids=fids)
    st = None
    if kind != "nocarry":
        st = BLD._carry_tri_attributes(mesh, wm, B.obj_built_floor_donors(str(p)))
    # donor attribute by vertex POSITION set (nudge compares against the un-nudged donor via the same index map)
    dw = wm.world_verts()
    if kind == "nudge":
        bykey = {frozenset(int(i) for i in t.vtx): BLD.tri_attr(t.tri_flags) for t in wm.tris}
        got = [(frozenset(int(i) for i in t.vtx), BLD.tri_attr(t.tri_flags)) for t in mesh.tris]
    else:
        bykey = {pos_key(dw, t): BLD.tri_attr(t.tri_flags) for t in wm.tris}
        mv = mesh.world_verts()
        got = [(pos_key(mv, t), BLD.tri_attr(t.tri_flags)) for t in mesh.tris]
    bad = sum(1 for k, a in got if bykey.get(k) != a)
    lowbad = sum(1 for t in mesh.tris if (t.tri_flags & 0xFF) != 0x01)
    meaningful_bad = sum(1 for k, a in got if bykey.get(k) != a and
                         ((bykey.get(k) or 0) | a) & (BLD.TRI_ATTR_STEP2 | BLD.TRI_ATTR_CPC | BLD.TRI_ATTR_NPC))
    return bad, meaningful_bad, lowbad, len(mesh.tris), st


KINDS = ("identity", "nocarry", "renumber", "nudge", "unnamed")
res = {k: {"fields_exact": 0, "fields": 0, "bad_tris": 0, "meaningful_bad_tris": 0, "low_bad": 0, "tris": 0,
           "unresolved": 0, "how": Counter(), "worst": []} for k in KINDS}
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
                    bad, mbad, lowbad, n, st = judge(wm, kind, rng, tmp)
                except Exception as e:  # noqa: BLE001
                    errors[f"{folder}:{kind}"] = repr(e)
                    continue
                r = res[kind]
                r["fields"] += 1
                r["fields_exact"] += bad == 0
                r["bad_tris"] += bad
                r["meaningful_bad_tris"] += mbad
                r["low_bad"] += lowbad
                r["tris"] += n
                if st:
                    r["unresolved"] += st["unresolved"]
                    for h in ("floor", "face", "position"):
                        r["how"][h] += st[h]
                if mbad:
                    r["worst"].append((mbad, folder))
for k in KINDS:
    res[k]["worst"] = sorted(res[k]["worst"], reverse=True)[:10]
    res[k]["how"] = dict(res[k]["how"])
OUT.write_text(json.dumps({"results": res, "errors": errors}, indent=1), encoding="utf-8")
for k in KINDS:
    r = res[k]
    print(f"{k:9} fields exact {r['fields_exact']}/{r['fields']}  bad tris {r['bad_tris']}/{r['tris']}  "
          f"meaningful bad {r['meaningful_bad_tris']}  low-byte bad {r['low_bad']}  unresolved {r['unresolved']}  "
          f"how {r['how']}  worst {r['worst'][:4]}")
print("errors:", len(errors), list(errors.items())[:5])
