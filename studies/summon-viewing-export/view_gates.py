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


# ================================================================ G2 (R2): the cast camera
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
G2_OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\g2")
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
G2_DEFAULT = (227, 186, 179, 38, 381)
#: the written camera vs the plugin's EXACT float projection (the construction's own error; the integer
#: GTE's truncation, ~1 px, is disclosed separately) -- calibrated on ef227: median 0.07, p99 0.17, max 0.20
G2_P99, G2_MAX = 0.25, 0.5
G2_DEPTHS = (300, 1000, 3000, 10000, 20000)
G2_SCREEN = [(x, y) for x in (20, 100, 160, 220, 300) for y in (20, 80, 120, 160, 210)]


def _written_camera(glb_path):
    """{frame: (translation, rotation, yfov)} read back from the WRITTEN glb's animation 0, the way a viewer
    reads it: each track through its CHANNEL's sampler and target (never by sampler position)."""
    from ff9mapkit.summons.view import frame as F
    g, b = _gltf_io.read_glb(glb_path)
    an = g["animations"][0]
    by = {}
    for c in an["channels"]:
        t = c["target"]
        ptr = ((t.get("extensions") or {}).get("KHR_animation_pointer") or {}).get("pointer")
        by[(t.get("node"), t.get("path"), ptr)] = an["samplers"][c["sampler"]]
    cam_node = next(i for i, n in enumerate(g["nodes"]) if "camera" in n)
    s_t = by[(cam_node, "translation", None)]
    s_r = by[(cam_node, "rotation", None)]
    s_y = by[(None, "pointer", "/cameras/%d/perspective/yfov" % g["nodes"][cam_node]["camera"])]

    def track(s):
        return ([v[0] for v in _gltf_io.decode_accessor(g, b, s["input"])],
                _gltf_io.decode_accessor(g, b, s["output"]))
    (tt, tr), (rt, rot), (yt, yf) = track(s_t), track(s_r), track(s_y)
    assert tt == rt == yt, "the camera tracks do not share one time base"
    return {round(t * F.FPS): (tr[i], rot[i], yf[i][0]) for i, t in enumerate(tt)}


def _degenerate(row) -> bool:
    from ff9mapkit.summons.view import camera as CAM
    return CAM.native_camera(row["M"], row["H"]) is None


def _probes(row):
    """World points (PSX units, integer) in front of a frame's native camera, with the plugin's exact float
    projection and its integer GTE projection."""
    from ff9mapkit.summons.view import camera as CAM, gte
    mr, mt = gte.matrix_from_words(row["M"])
    ri = CAM._inv([[v / gte.ONE for v in r] for r in mr])
    out = []
    for sx, sy in G2_SCREEN:
        for z in G2_DEPTHS:
            c = [(sx - row["OFX"]) * z / row["H"], (sy - row["OFY"]) * z / row["H"], z]
            w = [round(sum(ri[i][k] * (c[k] - mt[k]) for k in range(3))) for i in range(3)]
            ex, ey, ez = gte.pinhole(row["M"], row["H"], w, ofx=row["OFX"], ofy=row["OFY"])
            ix, iy, iz = gte.project(row["M"], row["H"], w, ofx=row["OFX"], ofy=row["OFY"])
            if ez < 100 or not (-1024 < ix < 1023 and -1024 < iy < 1023):
                continue
            out.append((w, (ex, ey), (ix, iy)))
    return out


def _project(key, w, *, focal=None, ofs=(0.0, 0.0)):
    import math
    from ff9mapkit.summons.view import camera as CAM
    from ff9mapkit.summons.view import frame as F
    tr, q, yf = key
    p = F.view_point(w)
    rot = CAM.matrix_from_quat(q)
    d = [p[k] - tr[k] for k in range(3)]
    g = [sum(rot[k][i] * d[k] for k in range(3)) for i in range(3)]
    if g[2] >= 0:
        return None
    f = focal if focal is not None else 120.0 / math.tan(yf / 2)
    return 160 + g[0] / -g[2] * f + ofs[0], 120 - g[1] / -g[2] * f + ofs[1]


def _score(errs):
    errs = sorted(errs)
    n = len(errs)
    return {"n": n, "median": errs[n // 2], "p99": errs[int(n * 0.99)], "max": errs[-1]} if n else {"n": 0}


def _ok(sc):
    return sc.get("n", 0) > 0 and sc["p99"] <= G2_P99 and sc["max"] <= G2_MAX


def g2_one(ef, cache):
    """G2a/G2b/G2c on one effect -> a result row."""
    import hashlib
    import math
    from ff9mapkit.summons.view import cast
    out_a, out_b = G2_OUT / ("ef%03d_a" % ef), G2_OUT / ("ef%03d_b" % ef)
    cap_a, capture_a, _ = cast.capture_effect(ef, game=GAME, out=out_a, cache=cache, reuse=False)
    cap_b, _cb, _ = cast.capture_effect(ef, game=GAME, out=out_b, cache=cache, reuse=False)
    res_a, res_b = cast.export_cast(cap_a), cast.export_cast(cap_b)
    same = (cap_a.read_bytes() == cap_b.read_bytes() and res_a["glb"].read_bytes() == res_b["glb"].read_bytes())
    chk = capture_a.manifest["self_checks"]["f13_next_row"]
    keys = _written_camera(res_a["glb"])
    rows = {r["frame"]: r for r in capture_a.camera}
    frames = sorted(keys)
    # a degenerate/mirrored frame has no projection to score; its key must HOLD the previous frame's camera
    held = [f for f in frames if _degenerate(rows[f])]
    held_ok = all(i > 0 and keys[f] == keys[frames[i - 1]] for i, f in enumerate(frames) if f in held)
    held_ok &= not held or any(("[%d" % held[0]) in n or (" %d" % held[0]) in n for n in res_a["notes"])
    sample = [f for f in frames[::5] if f not in held]
    main, integer = [], []
    ctl = {"OFX+1": [], "H+1": [], "H-1": [], "previous frame": [], "t=f/30": []}
    for f in sample:
        r = rows[f]
        key = keys[f]
        prev = keys.get(f - 1)
        half = keys.get(max(frames[0], round(f / 2)))
        for w, (ex, ey), (ix, iy) in _probes(r):
            p = _project(key, w)
            if p is None:
                continue
            main.append(max(abs(p[0] - ex), abs(p[1] - ey)))
            integer.append(max(abs(p[0] - ix), abs(p[1] - iy)))
            q = _project(key, w, ofs=(1.0, 0.0))
            ctl["OFX+1"].append(max(abs(q[0] - ex), abs(q[1] - ey)))
            h = 120.0 / math.tan(key[2] / 2)
            for name, dh in (("H+1", 1), ("H-1", -1)):
                q = _project(key, w, focal=h + dh)
                ctl[name].append(max(abs(q[0] - ex), abs(q[1] - ey)))
            for name, k2 in (("previous frame", prev), ("t=f/30", half)):
                if k2 is None:
                    continue
                q = _project(k2, w)
                ctl[name].append(1e9 if q is None else max(abs(q[0] - ex), abs(q[1] - ey)))
    sc = _score(main)
    controls = {k: _score(v) for k, v in ctl.items()}
    return {"ef": ef, "frames": (frames[0], frames[-1]), "keys": len(frames), "f13": chk,
            "held": held, "held_ok": held_ok,
            "f13_ok": chk["of"] > 0 and chk["agree"] == chk["of"] and chk["control_same_row"] < chk["of"] / 2,
            "deterministic": same, "camera": sc, "integer": _score(integer), "controls": controls,
            "controls_fail": all(not _ok(c) for c in controls.values()), "glb": str(res_a["glb"]),
            "capture": capture_a, "notes": res_a["notes"],
            "glb_sha": hashlib.sha256(res_a["glb"].read_bytes()).hexdigest()[:16]}


def g2_blender(row) -> dict:
    """Import the written cast through the add-on in Blender 5.1; project probe points with Blender's camera."""
    import json
    import subprocess
    from ff9mapkit.summons.view import frame as F
    cap = row["capture"]
    rows = {r["frame"]: r for r in cap.camera}
    frames = [f for f in sorted(_written_camera(row["glb"])) if not _degenerate(rows[f])]
    pick = [frames[int(i * (len(frames) - 1) / 5)] for i in range(6)]
    probes = []
    for f in pick:
        pts, exp = [], []
        for w, (ex, ey), _ in _probes(rows[f]):
            p = F.view_point(w)
            pts.append([p[0], -p[2], p[1]])                     # glTF Y-up -> Blender Z-up
            exp.append([ex, ey])
        probes.append({"frame": f, "points": pts, "expect": exp})
    work = G2_OUT / ("ef%03d_blender" % row["ef"])
    work.mkdir(parents=True, exist_ok=True)
    pj, rj = work / "probes.json", work / "report.json"
    rj.unlink(missing_ok=True)                                   # never score a previous run's report
    pj.write_text(json.dumps(probes), encoding="utf-8")
    cp = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                         str(Path(__file__).with_name("blender_cast_check.py")), "--", row["glb"], str(pj), str(rj),
                         str(_REPO / "ff9mapkit" / "blender")], capture_output=True, text=True, timeout=600)
    if cp.returncode != 0 or not rj.is_file():
        return {"error": "Blender exited %s: %s" % (cp.returncode, (cp.stderr or cp.stdout)[-600:])}
    return json.loads(rj.read_text(encoding="utf-8"))


def g2(efs, blender: bool) -> int:
    if not GAME.is_dir():
        print("G2: no FF9 install at %s -- MISSING" % GAME)
        return 2
    cache = G2_OUT / "plugin-cache"
    ok = True
    print("G2  ef   frames     self-check  same-bytes  camera vs exact (median/p99/max px)   vs integer GTE    controls")
    rows = []
    for ef in efs:
        r = g2_one(ef, cache)
        rows.append(r)
        good = r["f13_ok"] and r["deterministic"] and _ok(r["camera"]) and r["controls_fail"] and r["held_ok"]
        if r["held"]:
            print("         held frame(s) %s: key = the previous frame's, and noted -> %s"
                  % (r["held"], "yes" if r["held_ok"] else "NO"))
        ok &= good
        c, i = r["camera"], r["integer"]
        print("    %03d  %4d-%-4d  %4d/%-4d   %-10s  %.3f / %.3f / %.3f              %.2f/%.2f/%.2f   %s  %s"
              % (ef, r["frames"][0], r["frames"][1], r["f13"]["agree"], r["f13"]["of"], r["deterministic"],
                 c["median"], c["p99"], c["max"], i["median"], i["p99"], i["max"],
                 "all FAIL" if r["controls_fail"] else "A CONTROL PASSED", "PASS" if good else "FAIL"))
        for name, sc in r["controls"].items():
            print("         control %-14s p99 %8.3f  max %10.3f  %s" % (name, sc.get("p99", -1), sc.get("max", -1),
                                                                        "fails (good)" if not _ok(sc) else "PASSES (bad)"))
        for n in r["notes"]:
            print("         note: " + n)
    if blender:
        if not BLENDER.is_file():
            print("G2 Blender: no Blender at %s -- MISSING" % BLENDER)
            return 2
        for r in rows[:2]:
            b = g2_blender(r)
            if "error" in b:
                print("G2 Blender ef%03d: FAILED to run: %s" % (r["ef"], b["error"]))
                ok = False
                continue
            a, pr, pl = b["addon"], b["projection"], b["plain_import"]
            view = r["frames"]
            k = a["keys"] or {}
            good = (a["fps"] == 15 and a["frame_range"] == list(view) and bool(a["camera"])
                    and a["camera_det"] > 0 and k.get("non_integer_frames") == 0
                    and k.get("interpolations") == ["CONSTANT"] and a["lens_keys"] == r["keys"]
                    and pr["points"] > 0 and pr["p99"] <= 0.5)
            pk = pl["keys"] or {}
            control = pl["fps"] != 15 and (pk.get("non_integer_frames", 0) > 0 or pl["frame_range"] != list(view))
            ok &= good and control
            print("G2 Blender ef%03d: add-on fps %s range %s camera %s det %.3f keys %s (%s non-integer) lens keys %s; "
                  "projection median %.3f p99 %.3f max %.3f px over %d points -> %s"
                  % (r["ef"], a["fps"], a["frame_range"], a["camera"], a["camera_det"], k.get("keys"),
                     k.get("non_integer_frames"), a["lens_keys"], pr["median"], pr["p99"], pr["max"], pr["points"],
                     "PASS" if good else "FAIL"))
            print("    control, plain glTF import: fps %s range %s, %s of %s keys off integer frames -> %s"
                  % (pl["fps"], pl["frame_range"], pk.get("non_integer_frames"), pk.get("keys"),
                     "differs (good)" if control else "SAME (the add-on setup proves nothing)"))
    print("G2", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="gate", required=True)
    p0 = sub.add_parser("g0", help="R0: the textured quad fan on real creature exports")
    p0.add_argument("--ef", default=",".join(str(e) for e in G0_DEFAULT))
    p2 = sub.add_parser("g2", help="R2: the cast camera (capture, export, read back) + Blender import")
    p2.add_argument("--ef", default=",".join(str(e) for e in G2_DEFAULT))
    p2.add_argument("--no-blender", action="store_true")
    a = ap.parse_args(argv)
    if a.gate == "g0":
        return g0([int(t) for t in a.ef.split(",") if t.strip()])
    if a.gate == "g2":
        return g2([int(t) for t in a.ef.split(",") if t.strip()], blender=not a.no_blender)
    return 2


if __name__ == "__main__":
    sys.exit(main())
