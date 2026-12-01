r"""THE VIEW GATES -- install/corpus-gated proofs for studies/summon-viewing-export/PLAN.md.

    py studies\summon-viewing-export\view_gates.py g0                # R0: the textured quad fan, real creatures
    py studies\summon-viewing-export\view_gates.py g0 --ef 227,186   # a subset

Each gate scores the WRITTEN artifact (the .glb the kit wrote), names a control that must fail, and exits
0 (pass), 1 (a gate failed) or 2 (an input is missing -- never a silent skip). These are NOT pytest: they read
the user's locally extracted stock containers (C:\gd\SCRATCH\summon-format\ef###.bytes, never committed) and
write decoded art only to a throw-away temp folder outside the repo, deleted on exit.

G0 (R0) -- every textured quad of a real creature export is split on its Z-order diagonal. For each FT4 face
the written .glb's two triangles must wind the same way in UV space (one face, one orientation). CONTROL: the
pre-R0 split (0,2,3), rebuilt from the same written corners, must wind the other way on EVERY quad -- if it
ever agrees, the instrument cannot tell a bowtie from a fan and the gate fails. Pinned: Bahamut ef227 scores
83 textured quads (the viewing survey's count), Ramuh ef186 577 (+1 with flat UVs). A creature with nothing
scored, or more than 5% UV-degenerate quads, fails -- a UV regression must not pass at 0/0.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

# study scripts silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io  # noqa: E402
from ff9mapkit.summons import build, container, export  # noqa: E402

CORPUS = Path(r"C:\gd\SCRATCH\summon-format")
G0_DEFAULT = (227, 186, 179, 38, 261, 251)
#: textured quads per creature, SCORED ones (UV-degenerate quads -- a zero-area UV triangle has no winding --
#: are counted apart and may be at most 5% of a creature's quads, so a UV regression that flattens the
#: corners cannot pass at 0/0). Calibrated: stock data peaks at 2/125 = 1.6% (Leviathan ef179); a
#: constant-UV regression puts Bahamut at 83/83 = 100%.
G0_PINS = {227: 83, 186: 577}
G0_MAX_DEGENERATE = 0.05


def _area(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


def _ft4_pairs(blob, g, part_images):
    """Replay the build's face order: per mesh, per part (the submesh order is sorted part), the
    triangle-pair offsets of every FT4 face in a TEXTURED part. -> {mesh: {part: [first_tri_index, ...]}}"""
    out = {}
    for mi, mesh in enumerate(g.meshes):
        per_part, counts = {}, {}
        for prim in container.iter_primitives(blob, g, mesh):
            part = prim.get("part", build.UNBOUND_PART) if prim.get("uv") else build.UNBOUND_PART
            part = part if part in part_images else build.UNBOUND_PART
            k = counts.get(part, 0)
            if len(prim["v"]) == 4 and part != build.UNBOUND_PART:
                per_part.setdefault(part, []).append(k)
            counts[part] = k + (2 if len(prim["v"]) == 4 else 1)
        out[mi] = (sorted(counts), per_part)
    return out


def g0_one(ef: int, work: Path) -> dict:
    src = CORPUS / f"ef{ef:03d}.bytes"
    if not src.exists():
        return {"ef": ef, "missing": str(src)}
    blob = src.read_bytes()
    mp = container.creature_package(blob)
    if mp is None:
        return {"ef": ef, "missing": "no creature package"}
    g = container.creature_geom(blob, mp)
    part_images, notes = export.resolve_textures(blob, mp, True)
    if part_images is None:
        return {"ef": ef, "missing": "untextured export: " + "; ".join(notes)}
    out = work / f"ef{ef:03d}_g0.glb"
    export.export_summon_glb(src, out, anims="none", textures=True)
    gltf, bin_ = _gltf_io.read_glb(out)
    pairs = agree = control_agree = degenerate = 0
    for mi, (parts, per_part) in _ft4_pairs(blob, g, part_images).items():
        prims = gltf["meshes"][mi]["primitives"]
        assert len(prims) == len(parts), (ef, mi, len(prims), parts)
        for pi, part in enumerate(parts):
            if part not in per_part:
                continue
            prim = prims[pi]
            uv = _gltf_io.decode_accessor(gltf, bin_, prim["attributes"]["TEXCOORD_0"])
            idx = [i[0] for i in _gltf_io.decode_accessor(gltf, bin_, prim["indices"])]
            tri = [(idx[i], idx[i + 2], idx[i + 1]) for i in range(0, len(idx), 3)]   # undo the [a,c,b] write
            for k in per_part[part]:
                (c0, c1, c2), (d1, c3, d2) = tri[k], tri[k + 1]
                if (d1, d2) != (c1, c2):                # the written pair is not the Z fan's shared edge
                    pairs += 1
                    continue
                a0 = _area(uv[c0], uv[c1], uv[c2])
                a1 = _area(uv[c1], uv[c3], uv[c2])
                bow = _area(uv[c0], uv[c2], uv[c3])
                pairs += 1
                if a0 == 0 or a1 == 0 or bow == 0:
                    degenerate += 1
                    continue
                agree += (a0 > 0) == (a1 > 0)
                control_agree += (a0 > 0) == (bow > 0)
    return {"ef": ef, "pairs": pairs, "agree": agree, "control_agree": control_agree, "degenerate": degenerate}


def g0(efs) -> int:
    work = Path(tempfile.mkdtemp(prefix="ff9view_g0_"))
    try:
        rows = [g0_one(ef, work) for ef in efs]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    missing = [r for r in rows if "missing" in r]
    for r in missing:
        print(f"G0 ef{r['ef']:03d}: INPUT MISSING -- {r['missing']}")
    if missing:
        return 2
    ok = True
    print("G0  ef     quads  same-winding  control(0,2,3)-agrees  degenerate")
    for r in rows:
        scored = r["pairs"] - r["degenerate"]
        good = (scored > 0 and r["agree"] == scored and r["control_agree"] == 0
                and r["degenerate"] <= G0_MAX_DEGENERATE * r["pairs"])
        pin = G0_PINS.get(r["ef"])
        if pin is not None and r["agree"] != pin:
            good = False
        ok &= good
        print(f"    {r['ef']:03d}  {r['pairs']:6d}  {r['agree']:5d}/{scored:<6d}  {r['control_agree']:5d}"
              f"                  {r['degenerate']:4d}   {'PASS' if good else 'FAIL'}"
              + (f"  (pin {pin})" if pin is not None else ""))
    print("G0", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="gate", required=True)
    p0 = sub.add_parser("g0", help="R0: the textured quad fan on real creature exports")
    p0.add_argument("--ef", default=",".join(str(e) for e in G0_DEFAULT))
    a = ap.parse_args(argv)
    if a.gate == "g0":
        return g0([int(t) for t in a.ef.split(",") if t.strip()])
    return 2


if __name__ == "__main__":
    sys.exit(main())
