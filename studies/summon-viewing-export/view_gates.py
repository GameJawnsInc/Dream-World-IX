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
import time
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


def _camera_probes(cap, frames) -> list:
    """G2's Blender probes: on six written key frames spread over the cast (never a degenerate one), world points in
    front of the native camera (Blender coordinates) and where the plugin's exact float projection puts them."""
    from ff9mapkit.summons.view import frame as F
    rows = {r["frame"]: r for r in cap.camera}
    frames = [f for f in frames if not _degenerate(rows[f])]
    pick = [frames[int(i * (len(frames) - 1) / 5)] for i in range(6)]
    probes = []
    for f in pick:
        pts, exp = [], []
        for w, (ex, ey), _ in _probes(rows[f]):
            p = F.view_point(w)
            pts.append([p[0], -p[2], p[1]])                     # glTF Y-up -> Blender Z-up
            exp.append([ex, ey])
        probes.append({"frame": f, "points": pts, "expect": exp})
    return probes


def _g2_blender_ok(b, view, n_keys) -> tuple:
    """G2's Blender verdict on one report -> (the add-on's import is right, the plain import's control differs)."""
    a, pr, pl = b["addon"], b["projection"], b["plain_import"]
    k = a["keys"] or {}
    good = (a["fps"] == 15 and a["frame_range"] == list(view) and bool(a["camera"])
            and a["camera_det"] > 0 and k.get("non_integer_frames") == 0
            and k.get("interpolations") == ["CONSTANT"] and a["lens_keys"] == n_keys
            and pr["points"] > 0 and pr["p99"] <= 0.5)
    pk = pl["keys"] or {}
    control = pl["fps"] != 15 and (pk.get("non_integer_frames", 0) > 0 or pl["frame_range"] != list(view))
    return good, control


def g2_blender(row) -> dict:
    """Import the written cast through the add-on in Blender 5.1; project probe points with Blender's camera."""
    import json
    import subprocess
    probes = _camera_probes(row["capture"], sorted(_written_camera(row["glb"])))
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
            good, control = _g2_blender_ok(b, view, r["keys"])
            pk = pl["keys"] or {}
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


# ================================================================ G3 (R3): the creature (gate_creature.py)
G3_OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\g3")


def _g3_blender_ok(c, span, GC) -> bool:
    """G3's Blender verdict on one report's ``creature``: Blender's armature-deformed vertices within ``G3A_REST`` of
    the rest span of the plugin's, the hide keys read back, the armature found by name, every mesh compared on at
    least one sampled key (neither keyed hidden nor collapsed at scale 0), a mirrored key's determinant negative, the
    flight at scale 0 where the plugin did not draw it and not where it did."""
    hide_ok = all(h == v == w for checks in c["hide"].values() for _f, h, v, w in checks)
    return (c["vertices"] > 0 and c["unmatched"] == 0 and c["worst"] / span <= GC.G3A_REST and hide_ok
            and c.get("armature") is not None
            and all(isinstance(m, dict) and m["skipped_hidden"] + m.get("skipped_scale0", 0) < m["frames"]
                    for m in c["meshes"].values())
            and (c.get("mirrored_det") is None or c["mirrored_det"] < 0)
            and c.get("hidden_scale") is not None and max(abs(x) for x in c["hidden_scale"]) < 1e-6
            and c.get("shown_scale") is not None and max(abs(x) for x in c["shown_scale"]) > 1e-6)


def g3(efs, blender: bool) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_creature as GC
    if not GAME.is_dir():
        print("G3: no FF9 install at %s -- MISSING" % GAME)
        return 2
    cache = G2_OUT / "plugin-cache"
    ok = True
    rows = []

    def says(passed):
        return "fails (good)" if passed else "PASSES (bad)"
    for ef in efs:
        r = GC.one(ef, GAME, G3_OUT, cache)
        rows.append(r)
        vm, a, s6 = r["vmap"], r["g3a"], r["g3a_ctl_shift6"]
        bc, b6, lg, rv = r["g3bc"], r["g3b_ctl_shift6"], r["g3b_ctl_legacy"], r["g3c_sens_reversed"]
        d, st = r["g3d"], r["g3d_stale"]
        gv = vm["ok"]
        ga = a["keys"] > 0 and a["rest"] <= GC.G3A_REST and s6["rest"] > GC.G3A_REST
        if "g3a_ctl_chain" in r:
            ga &= r["g3a_ctl_chain"]["rest"] > GC.G3A_REST
        flat_ratio = r["g3a_ctl_flat"]["rest"] / max(a["rest"], 1e-12)
        if ef == 179:
            ga &= flat_ratio >= GC.G3A_FLAT_RATIO
        gb = bc["cand"] > 0 and bc["rate"] >= GC.G3B_MIN.get(ef, 0.0) and bc["rate2"] >= GC.G3B_MIN_2PX \
            and b6["rate"] < bc["rate"] / 2 and lg["rate"] < bc["rate"] / 2
        gc_ = (bc["tris"] > 0 and bc["agree"] >= GC.G3C_AGREE
               and abs(bc["front_written"] - bc["front_native"]) <= GC.G3C_TOL
               and rv["agree"] is not None and rv["agree"] < 1.0 - GC.G3C_AGREE)
        gs = not r["show_hide"] and not r["hide_track"]
        gd = d["scorable"] > 0 and d["agree"] / d["scorable"] >= GC.G3D_MIN
        if "g3d_ctl_fresh" in r:
            fr = r["g3d_ctl_fresh"]
            gd &= fr["agree"] / max(fr["scorable"], 1) < GC.G3D_MIN
        gd &= st["n_fails"] == 0 and not st["insane_drawn"] and (ef != 227 or st["stale"] > 0)
        good = gv and ga and gb and gc_ and gs and gd
        ok &= good
        print("G3 ef%03d  %s  (%d keys%s)" % (ef, "PASS" if good else "FAIL", r["keys"],
                                             ", capture reused" if r["reused"] else ""))
        print("   vertex map: %d written vertices -> container vertices, %d unmatched, %d on another bone, "
              "%d face corners uncovered; %d written triangles join the container's, %d missing, %d extra -> %s"
              % (vm["written"], vm["unmatched"], vm["wrong_joint"], vm["uncovered"], vm["tris"],
                 vm["tri_native_only"], vm["tri_written_only"], "ok" if gv else "FAIL"))
        print("   G3a written skin vs plugin bone x container vertex: max %.4f%% of the rest span (posed %.4f%%) "
              "on %d drawn keys -> %s" % (100 * a["rest"], 100 * a["posed"], a["keys"], "ok" if ga else "FAIL"))
        print("       control, the pose 6 keys earlier: %.3f%% %s" % (100 * s6["rest"], says(s6["rest"] > GC.G3A_REST)))
        if "g3a_ctl_chain" in r:
            c = r["g3a_ctl_chain"]["rest"]
            print("       control, the chain layout: %.3f%% %s" % (100 * c, says(c > GC.G3A_REST)))
        print("       %s the flat layout: %.4f%% of the rest span = %.2fx the cast's%s"
              % ("control," if ef == 179 else "(for the record)", 100 * r["g3a_ctl_flat"]["rest"], flat_ratio,
                 (" (need >= %.1fx) %s" % (GC.G3A_FLAT_RATIO, says(flat_ratio >= GC.G3A_FLAT_RATIO))) if ef == 179 else ""))
        print("   G3b the plugin's drawn faces through the written camera: within 1 px %d/%d = %.4f (need >= %.2f), "
              "within 2 px %.4f (need >= %.2f) -> %s"
              % (bc["hit"], bc["cand"], bc["rate"], GC.G3B_MIN.get(ef, 0.0), bc["rate2"], GC.G3B_MIN_2PX,
                 "ok" if gb else "FAIL"))
        print("       controls: pose 6 keys earlier %.4f, the legacy mirror %.4f" % (b6["rate"], lg["rate"]))
        print("   G3c winding of the written index triangles: %.4f agree with the native class (need >= %.2f); "
              "front share written %.4f vs native %.4f (+-%.2f) over %d triangles -> %s"
              % (bc["agree"] or -1, GC.G3C_AGREE, bc["front_written"] or -1, bc["front_native"] or -1, GC.G3C_TOL,
                 bc["tris"], "ok" if gc_ else "FAIL"))
        print("       sensitivity, the index buffer reversed: %.4f agree" % (rv["agree"] or -1))
        print("   show/hide: the written flight shows the creature exactly where the plugin drew it, and the "
              "per-mesh track hides what the mask hid -> %s%s"
              % ("ok" if gs else "FAIL", "" if gs else " (flight differs on %s; mesh track on %s)"
                 % (r["show_hide"][:12], r["hide_track"][:12])))
        print("   G3d drawn gate vs projection: %d/%d scorable ticks -> %s %s"
              % (d["agree"], d["scorable"], "ok" if gd else "FAIL", d["bad"][:4]))
        if "g3d_ctl_fresh" in r:
            fr = r["g3d_ctl_fresh"]
            print("       control, the retired fresh() rule: %d/%d %s"
                  % (fr["agree"], fr["scorable"], says(fr["agree"] / max(fr["scorable"], 1) < GC.G3D_MIN)))
        print("       control, the in-arena test alone: %d tick(s) it would admit, %d of them drawing on a "
              "primitive with a sane block%s; drawn blocks insane: %s"
              % (st["stale"], st["n_fails"], " %s" % st["fails"] if st["fails"] else "", st["insane_drawn"] or "none"))
        for n in r["notes"]:
            print("   note: " + n)
    if blender:
        if not BLENDER.is_file():
            print("G3 Blender: no Blender at %s -- MISSING" % BLENDER)
            return 2
        for r in rows:
            # Bahamut (mirror, zero scale), Ramuh (hide mask), Madeen (bones hung from the flight), Leviathan
            # (chained non-uniform scale: Blender must compose the sheared children as glTF does)
            if r["ef"] not in (227, 186, 251, 179):
                continue
            b = GC.run_blender(r, BLENDER, Path(__file__).with_name("blender_cast_check.py"),
                               _REPO / "ff9mapkit" / "blender", G3_OUT / ("ef%03d_blender" % r["ef"]))
            if "error" in b:
                print("G3 Blender ef%03d: FAILED to run: %s" % (r["ef"], b["error"]))
                ok = False
                continue
            c = b["creature"]
            span = r["span"]
            hide_ok = all(h == v == w for checks in c["hide"].values() for _f, h, v, w in checks)
            good = _g3_blender_ok(c, span, GC)
            ok &= good
            skipped = sum(m["skipped_hidden"] for m in c["meshes"].values() if isinstance(m, dict))
            skipped0 = sum(m.get("skipped_scale0", 0) for m in c["meshes"].values() if isinstance(m, dict))
            print("G3 Blender ef%03d: armature %s (of %s); %d vertices (%d unmatched), worst %.4f%% of the rest span "
                  "(%d mesh-frames keyed hidden, %d at scale 0, not compared); mirrored det %s; flight scale where "
                  "not drawn %s, where drawn %s; hide keys %s; %d prop object(s) -> %s"
                  % (r["ef"], c["armature"], c.get("armatures"), c["vertices"], c["unmatched"],
                     100 * c["worst"] / span, skipped, skipped0, c.get("mirrored_det"), c.get("hidden_scale"),
                     c.get("shown_scale"), "ok" if hide_ok else c["hide"], (b.get("props") or {}).get("objects", 0),
                     "PASS" if good else "FAIL"))
    print("G3", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# ================================================================ G5 (R5): the props (gate_props.py)
def _nan(x) -> bool:
    import math
    return x is None or math.isnan(x)


def _pc(x) -> str:
    return "n/a" if _nan(x) else f"{100 * x:.3f}%"


def _r5b(ef: int, p: dict, GP) -> tuple:
    """Print R5b's G5c / G5e on one effect -> (every gate passed and every control failed, a control was n/a)."""
    if "missing" in p:
        print(f"   R5b  INPUT MISSING -- {p['missing']}")
        return False, True
    v, m, c = p["verdict"], p["map"], p["ctl"]
    ok, na = all(v.values()), False
    for why in m.get("refused") or ():
        print(f"   R5b  INPUT REFUSED -- an ambiguous written mesh, read by no gate (gate_props.mesh_reading): {why}")

    def says(failed: bool) -> str:
        return "fails (good)" if failed else "PASSES (bad)"
    print(f"   R5b  exported in {p['export_s']}s, gated in {p['seconds']}s ({p['node_keys']} node-keys on {p['keys']} keys)"
          f" -> {p['glb']}")
    print(f"   G5c-map  {m['meshes']} meshes / {m['nodes']} nodes ({m['exploded']} exploded, {m['targets']} morph targets):"
          f" {m['failures']} failures {m['by_kind'] if m['failures'] else ''}; winding rule share min "
          f"{m['rule_share_min']:.4f}, {m['unnamed_faces']} container triangles no written one names (each a "
          f"failure)  {'PASS' if v['map'] else 'FAIL'}")
    print(f"   G5c-v    {p['v_found']}/{p['v_n']} node-keys on a raw gap window, worst {_pc(p['v_worst'])} of the posed"
          f" span (need <= {_pc(GP.G5C_V_TOL)}) at {p['v_worst_at']}  {'PASS' if v['v'] else 'FAIL'}")
    vs_f, vs_n = c["v_stale"]
    vs_ok = vs_n == 0 or vs_f <= GP.G5C_V_STALE_MAX * vs_n
    ok &= vs_ok
    print(f"            control, the TRS {GP.STALE_KEYS} keys earlier: {vs_f}/{vs_n} found  "
          f"{says(vs_ok) if vs_n else 'n/a (nothing moved)'}")
    pin = GP.G5C_P_PINS.get(ef)
    print(f"   G5c-p    1 px {_pc(p['p1'])} (need >= {_pc(max(GP.G5C_P_MIN_1PX, pin or 0))}), 2 px {_pc(p['p2'])} "
          f"(need >= {_pc(GP.G5C_P_MIN_2PX)}); front {_pc(p['front_p1'])} / {_pc(p['front_p2'])}, no-cull "
          f"{_pc(p['nc_p1'])} / {_pc(p['nc_p2'])}; divergent {_pc(p['div1'])} / {_pc(p['div2'])} "
          f"(need <= {_pc(GP.G5C_DIVERGENT_MAX)}); fold split {_pc(p['fold'])} (need <= {_pc(GP.G5C_FOLD_MAX)})"
          f"  {'PASS' if v['p'] else 'FAIL'}")
    print(f"            THE FOLD SPLIT set aside {p['fold_n']} culled quads the viewer shows by their second triangle "
          f"alone ({p['fold_n'] - p['fold_collapsed']} folded -- the first back -- and {p['fold_collapsed']} with the "
          f"first collapsed on screen): {p['fold_hit1']} of them on a packet (the plugin drew them), the largest "
          f"second triangle {p['fold_area_max']:g} px^2, {p['fold_200']} of >= 200 px^2 -- shown by any culling viewer,"
          f" decided by the game on the first triangle (disclosed; no static winding or sidedness follows it)")
    fq = p.get("fold_quads")
    if fq and fq.get("seen"):
        fs_h, fs_n = p.get("fold_second", (0, 0))
        od_b, od_n = p.get("o_fold_ds", (0, 0))
        print(f"            THE FOLD (R5c S9, the fold reading): fold quads {fq['seen']} in view, {fq['cand']} candidates, "
              f"{fq['hit1']} on a packet at 1 px; {fs_n} a candidate by their second triangle alone (R1's leftover: the "
              f"kit's first triangle back or edge-on), {fs_h} hit (G5c-p without them {_pc(p.get('p1_before_fold'))} / "
              f"{_pc(p.get('p2_before_fold'))}); never set aside by the fold split. G5c-o: {od_n} drawn "
              f"fold quads' second triangles doubleSided, {od_b} of them back by the packet (shown, as the GPU draws "
              f"them)")
    h1, c1, h2, c2 = p.get("nc_second_n", (0, 0, 0, 0))
    print(f"            no-cull quads a candidate by their second triangle alone (the first collapsed on screen; drawn "
          f"whole by the game, shown double-sided): {p.get('nc_second', 0)}, {h1}/{c1} on a packet at 1 px, {h2}/{c2} "
          f"at 2 px, the largest {p.get('nc_second_area_max', 0):g} px^2; G5c-p without them "
          f"{_pc(p.get('p1_before'))} / {_pc(p.get('p2_before'))}")
    print(f"   G5c-k    {p['k_n']} node-keys with >= {GP.G5C_K_CAND} candidates: min {p['k_min']:.4f} at {p['k_min_at']}"
          f" (need >= {GP.G5C_K_MIN}), {p['k_below_half']} under 0.5  {'PASS' if v['k'] else 'FAIL'}")
    mo, mn = p["o_mirrored"]
    fo, fn = p["o_folded"]
    print(f"   G5c-o    {p['o_n']} written triangles: {_pc(p['o'])} agree (culled {_pc(p['o_cull'])}, no-cull "
          f"{_pc(p['o_nc'])}; need >= {_pc(GP.G5C_O_MIN)}); THE FOLD's drawn half {fo}/{fn} (drawn whole by the "
          f"plugin, the second triangle hidden by a culling viewer: disclosed)  {'PASS' if v['o'] else 'FAIL'}")
    pins_ok = GP.fold_pins_ok(p, ef)                          # the R5c review: a dropped fold raises both
    ok &= pins_ok
    print(f"   fold pins  the fold split {p['fold_n']} (pin {GP.G5C_FOLD_PINS.get(ef, '-')}), the drawn half culled "
          f"{fo} (pin {GP.G5C_O_FOLDED_PINS.get(ef, '-')}): R5c S9's counts, a regression pin  "
          f"{'PASS' if pins_ok else 'FAIL'}")
    print(f"            THE MIRROR LAW: {mo}/{mn} triangles agree on {p['mir_node_keys']} mirrored node-keys "
          + (f"= {_pc(p['o_mir'])} (need >= {_pc(GP.G5C_O_MIN)})  {'PASS' if v['o_m'] else 'FAIL'}" if mn else
             "(none scored: n/a)"))
    print(f"            the flip split set aside {p['flip']} culled slivers (the integer and float cameras' classes "
          f"differ at the same corners; height <= {GP.FLIP_HEIGHT_MAX} px): {p['flip_kept']} with every corner "
          f"within 1 px, the tallest {p['flip_height_max']:.3f} px; {p['flip_tall']} taller turned faces kept as "
          f"candidates; {p['wound_off']} culled candidates the viewer shows whose float class is back")
    nud, al = c["nudge"], c["nudge_aliased"]
    if not _nan(al) and al > GP.ALIAS_MAX:
        na = True
        print(f"            control, nudged {GP.NUDGE_PX} px: aliased share {_pc(al)} > {_pc(GP.ALIAS_MAX)} -- n/a")
    else:
        n_ok = not (nud > GP.NUDGE_MAX)
        ok &= n_ok
        print(f"            control, nudged {GP.NUDGE_PX} px: {_pc(nud)} of {c['nudge_n']} non-aliased faces (need <= "
              f"{_pc(GP.NUDGE_MAX)}; aliased {_pc(al)}, all {_pc(c['nudge_all'])})  {says(n_ok)}")
    st = c["stale"]
    s_ok = c["stale_n"] == 0 or not (st > GP.STALE_MAX)
    ok &= s_ok
    print(f"            control, stale-{GP.STALE_KEYS}: {_pc(st)} of {c['stale_n']} non-aliased faces on "
          f"{c['stale_moved']} moved node-keys ({c['stale_still']} still; aliased {_pc(c['stale_aliased'])}, all "
          f"{_pc(c['stale_all'])}; need <= {_pc(GP.STALE_MAX)})  {says(s_ok) if c['stale_n'] else 'n/a'}")
    rt, rl = c["retired"], c["retired_last"]
    r_ok = all(x["faces"] == 0 or x["hit"] <= GP.RETIRED_MAX * x["faces"] for x in (rt, rl))
    ok &= r_ok
    print(f"            control, retired links ({rt['draws']} admitted): as read {rt['hit']}/{rt['faces']} non-aliased "
          f"faces on packets ({rt['aliased']} aliased), as last drawn ({rl['draws']}) {rl['hit']}/{rl['faces']} "
          f"({rl['aliased']} aliased; need <= {_pc(GP.RETIRED_MAX)})  "
          f"{says(r_ok) if rt['faces'] or rl['faces'] else 'n/a (no face in view)'}")
    sv, wn = c["wrong"]
    if not _nan(c["wrong_aliased"]) and c["wrong_aliased"] > GP.ALIAS_MAX:
        na = True
        print(f"            control, wrong GEOM: aliased share {_pc(c['wrong_aliased'])} > {_pc(GP.ALIAS_MAX)} -- n/a")
    else:
        w_ok = sv <= GP.WRONG_SURVIVE_MAX
        ok &= w_ok
        print(f"            control, wrong GEOM: {sv}/{wn} swaps survive (need <= {GP.WRONG_SURVIVE_MAX}; "
              f"{c['wrong_by_p']} under {GP.WRONG_P} at 1 px, {c['wrong_by_e']} by G5e-p; apart: "
              f"{c['wrong_doubled']} DOUBLED -- every hit past the node's own packets on another node's, adding no "
              f"G5e-p deficit -- {c['wrong_clustered']} CLUSTERED -- no face of it on packets no written face hits "
              f"alone -- and {c['wrong_indistinct']} indistinct; faces aliased {_pc(c['wrong_aliased'])})  "
              f"{says(w_ok) if wn else 'n/a (no sibling GEOM shown beside a node)'}")
        for x in c["wrong_past"][:10]:
            kind = GP.wrong_class(fresh=x[4], lone=x[5], added=x[7]).upper()
            print(f"              {kind:9s} f{x[0]} {x[1]} worn as {x[2]}: {x[3]}/{x[6]} hit, {x[4]} faces on packets "
                  f"no written face hits ({x[5]} on those alone), G5e-p +{x[7]}")
    ex, ec = p["e_x"], p["e_x_ctl"]
    ex_ok = ex["double"] == ex["outside"] == ex["creature"] == ex["pre"] == 0 and ex["ties"] > 0
    ctl_need = ef in GP.G5E_X_CONTROL
    ex_ctl = ec["double"] > 0
    ok &= ex_ok and (ex_ctl or not ctl_need)
    print(f"   G5e-x    {ex['ties']} ties on {ex['packets']} packets: double {ex['double']}, outside {ex['outside']}, "
          f"creature {ex['creature']}, pre {ex['pre']}  {'PASS' if ex_ok else 'FAIL'}")
    print(f"            control, tick-wide claims: {ec['double']} double-claimed ({p['e_x_ctl_s']}s)  "
          + (says(ex_ctl) if ctl_need else "(report only)"))
    print(f"   G5e-p    deficit {p['e_deficit']} over {p['e_matched']} matched prop faces (need <= "
          f"{GP.G5E_P_SHARE:g} of them), worst key {p['e_key_max']} (need <= {GP.G5E_P_KEY}){'' if p['creature_in_e'] else ', no creature'}"
          f" {p['e_keys'][:3] if p['e_keys'] else ''}  {'PASS' if v['e_p'] else 'FAIL'}")
    e = p["e_c"]
    print(f"   G5e-c    {e['found']}/{e['claims']} claimed packets re-found = {_pc(e['rate'])} (need >= "
          f"{_pc(GP.G5E_C_MIN)}), {e['unsupported']} draws with none {e['unsupported_at'] or ''}, {e['off_keys']} draws"
          f" off the keys  {'PASS' if v['e_c'] else 'FAIL'}")
    for kind, mr in (p.get("mutations") or {}).items():
        if mr is None:
            print(f"   mutation {kind:18s} n/a (nothing to mutate)")
            continue
        if kind == "reversed_indices":
            caught = mr["o"] <= GP.G5C_O_REVERSED_MAX and "o" in mr["failed"]
            why = f"G5c-o {_pc(mr['o'])} (need <= {_pc(GP.G5C_O_REVERSED_MAX)})"
        elif kind == "mirror_unwound":
            caught = "o_m" in mr["failed"]
            why = (f"THE MIRROR LAW's G5c-o {mr['o_mirrored'][0]}/{mr['o_mirrored'][1]}, G5c-k min {mr['k_min']:.3f} "
                   f"at {mr['k_min_at']}")
        elif kind == "duplicated_node":
            caught = "e_p" in mr["failed"]
            why = f"G5e-p deficit {mr['e_deficit']}, worst key {mr['e_key_max']}"
        elif kind == "second_reversed":
            # G5c-o reads every drawn quad's second triangle against its own class; G5c-p falls too where the viewer
            # then shows a culled quad's back half -- and THE FOLD SPLIT must never grow (it takes no wrong winding)
            caught = bool({"o", "p"} & set(mr["failed"])) and not mr["fold"] > p["fold"]
            why = (f"G5c-o {_pc(mr['o'])}, G5c-p {_pc(mr['p1'])} / {_pc(mr['p2'])}, the fold split {_pc(mr['fold'])} "
                   f"(the faithful cast's {_pc(p['fold'])}: a wrongly wound half is never set aside)")
        else:
            caught = bool(mr["failed"])
            why = (f"G5c-map {mr['map']} failures, G5c-v {mr['v'][0]}/{mr['v'][1]}, G5c-p {_pc(mr['p1'])}, "
                   f"G5e-c {_pc(mr['e_c'][0])} ({mr['e_c'][1]} draws with none)")
        ok &= caught
        print(f"   mutation {kind:18s} fails {','.join(mr['failed']) or 'NOTHING'} -- {why}  {says(caught)}")
    if m.get("refused"):
        # a mesh no gate could read leaves the effect unjudged: n/a (exit 2), never a pass. Only the refusal's OWN
        # consequences are excused -- its draws (G5e-c sets them apart) and the parts it left with nothing to score
        # (gate_props.verdicts) -- so any other failure, a control that passes or a mutation not caught, still fails
        # the run (exit 1): it is no missing input
        print(f"   R5b  n/a -- {len(m['refused'])} written mesh(es) refused as ambiguous"
              f" ({p['e_c'].get('refused', 0)} of their draws set apart from G5e-c)"
              + ("" if ok else "; and a gate, control or mutation FAILED beside them"))
        return ok, True
    return ok, na


def _exercised(ef: int, p: dict, GP) -> set:
    """The R5b controls (and mutations) this effect's run could fail -- a non-empty denominator. One effect may
    leave a control n/a (ef429 draws one prop: no sibling GEOM to swap, no retired link); a RUN must exercise
    every control somewhere, or it is n/a (exit 2), never a pass."""
    if "missing" in p:
        return set()
    c = p["ctl"]
    rt, rl = c["retired"], c["retired_last"]
    al = c["nudge_aliased"]
    out = {name for name, n in (("nudge", c["nudge_n"] if _nan(al) or al <= GP.ALIAS_MAX else 0),
                                ("stale-6", c["stale_n"]), ("G5c-v stale", c["v_stale"][1]),
                                ("retired link", rt["faces"] + rl["faces"]), ("wrong GEOM", c["wrong"][1]),
                                ("tick-wide claims", ef in GP.G5E_X_CONTROL)) if n}
    out |= {"mutation " + k for k, mr in (p.get("mutations") or {}).items() if mr is not None}
    return out


#: the R5b controls a run must exercise on some effect
R5B_CONTROLS = ("nudge", "stale-6", "G5c-v stale", "retired link", "wrong GEOM", "tick-wide claims")


def _fill(exercised: set, GP) -> list:
    """THE MUTATION FILL: the mutations the run's mutation effects left unexercised (n/a on each: ``mirror_unwound``
    wants a MIRRORED node, which ef227 and ef038 never draw) -- run alone on the run's other effects, in
    :func:`_schedule`'s order, until one applies (Ark draws 13 mirrored). A run where none applies is still n/a
    (``_never``)."""
    return [k for k in GP.MUTATIONS if "mutation " + k not in exercised]


def _schedule(efs, mutations) -> list:
    """THE MUTATION FILL is ORDER-FREE: ``g5`` gates the run's mutation effects first (in the order given), then the
    rest (in the order given) -- so a mutation every mutation effect left n/a runs on the FIRST other effect of the run
    where it applies, wherever ``--ef`` lists it (S7's fill reached only the effects after the last mutation effect:
    ``--ef 381,38,227`` exited 2). The summary still lists the effects in the order given."""
    return [ef for ef in efs if ef in mutations] + [ef for ef in efs if ef not in mutations]


# ---------------------------------------------------------------- R5c S6: THE BUILT ADD-ON
#: the add-on's source and the build script whose zip the gate's Blender runs import (never the source tree)
ADDON_SRC = _REPO / "ff9mapkit" / "blender"
#: the add-on Blender runs import -- set by :func:`use_built_addon` to the extracted zip; the source tree until then
#: (the g2 / g3 gates, which predate it)
ADDON_DIR = ADDON_SRC
#: the last commit whose add-on is 0.9.35 (R5c S5's fix; its vendored manifest already reads props v2): THE v1
#: CHECK's "0.9.35 code path", extracted with ``git archive``
ADDON_0935_COMMIT = "e3ad972c"


def _build_addon():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_ff9_build_addon", ADDON_SRC / "build_addon.py")
    BA = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(BA)
    return BA


def use_built_addon(work: Path) -> tuple[Path | None, str]:
    """THE BUILD: ``build_addon.py``'s zip for its ``VERSION`` (``dist/ff9mapkit_blender-<VERSION>.zip``), checked to
    hold this tree's add-on byte for byte (every file of the package, its synced version and vendored copies), and
    extracted under ``work`` -> (the folder Blender's ``sys.path`` takes, the version) -- or (None, why): no zip, or
    a stale one (rebuild: ``py ff9mapkit/blender/build_addon.py``)."""
    import zipfile
    global ADDON_DIR
    BA = _build_addon()
    zp = ADDON_SRC / "dist" / f"ff9mapkit_blender-{BA.VERSION}.zip"
    if not zp.is_file():
        return None, f"no built add-on {zp.name} -- run py ff9mapkit/blender/build_addon.py"
    src = {p.relative_to(BA.PKG).as_posix(): p for p in BA.PKG.rglob("*")
           if p.is_file() and not any(part in BA.EXCLUDE_DIRS for part in p.parts) and p.suffix != ".pyc"}
    dest = Path(work) / "addon" / "ff9mapkit_blender"
    if dest.parent.exists():
        shutil.rmtree(dest.parent)
    with zipfile.ZipFile(zp) as z:
        names = set(z.namelist())
        if names != set(src):
            return None, f"{zp.name} is stale: its files differ from the source's ({sorted(names ^ set(src))[:4]})"
        stale = [n for n in sorted(names) if z.read(n) != src[n].read_bytes()]
        if stale:
            return None, f"{zp.name} is stale: {stale[:4]} differ from the source -- rebuild it"
        z.extractall(dest)
    ver = tuple(int(x) for x in BA.VERSION.split("."))
    init = (dest / "__init__.py").read_text(encoding="utf-8")
    if f'"version": ({ver[0]}, {ver[1]}, {ver[2]})' not in init or f'version = "{BA.VERSION}"' not in \
            (dest / "blender_manifest.toml").read_text(encoding="utf-8"):
        return None, f"{zp.name}'s manifest / bl_info are not {BA.VERSION} (sync_version did not run)"
    ADDON_DIR = dest.parent
    return ADDON_DIR, BA.VERSION


def _addon_ok(b: dict) -> bool:
    """The Blender run imported THE BUILD: its bl_info version the build's, its file under the extracted zip."""
    a = b.get("addon") or {}
    ver = tuple(int(x) for x in _build_addon().VERSION.split("."))
    f = a.get("file")
    return tuple(a.get("version") or ()) == ver and f is not None and \
        Path(f).resolve().is_relative_to(Path(ADDON_DIR).resolve())


# ---------------------------------------------------------------- S7: BLENDER-P (blender_cast_check.py, blender_props)
def _g5_blender(ef: int, p: dict, cap, GP, *, glb=None, work=None) -> dict:
    """Import the WRITTEN cast (``p["glb"]``) through the add-on in Blender 5.1 and read back the camera (G2's
    probes), the creature (G3's payload, on this file) and the props (``gate_props.blender_payload``: BLENDER-P), and
    -- R5c S6 -- the props' LOOK (``blender_look.payload``: BLENDER-P's look parts). ``glb``: import THAT file
    instead -- every payload still the written cast's (the per-run controls' mutated files are judged against the
    faithful one)."""
    import json
    import blender_look as BL
    import gate_creature as GC
    from ff9mapkit.summons.view import creature as CR
    t0 = time.time()
    pw = GP.PropsWritten(p["glb"])
    W = pw.W
    r3 = {"ef": ef, "glb": str(glb or p["glb"]), "W": W, "cap": cap, "span": 1.0}
    # a cast that writes NO creature (camera only: ef429, whose capture holds none the kit reads) is checked as such:
    # Blender must make no armature and no creature mesh of it (``_no_creature_ok``)
    creature = W.skin is not None
    if creature:
        nat = GC.Native(cap.container)
        model, _tn, _mc = CR.creature_model(cap.container, ef)
        vis = json.loads(Path(p["view"]).read_text(encoding="utf-8")).get("mesh_visibility") or {}
        r3.update(nat=nat, map=GC.VertexMap(W, nat, model), span=GC.rest_span(nat, model), mesh_visibility=vis)
    payload = GP.blender_payload(pw)
    work = work or GP.G5_OUT / f"ef{ef:03d}" / "blender"
    look = BL.payload(p["glb"], p["view"], work)
    t1 = time.time()
    b = GC.run_blender(r3, BLENDER, Path(__file__).with_name("blender_cast_check.py"), ADDON_DIR, work,
                       probes=_camera_probes(cap, W.frames), props=payload,
                       creature=None if creature else GC.NO_CREATURE, look=look)
    return {"report": b, "expect": payload["expect"], "span": r3["span"], "view": (W.frames[0], W.frames[-1]),
            "keys": len(W.frames), "payload_s": round(t1 - t0, 1), "blender_s": round(time.time() - t1, 1),
            "creature": creature, "capture_creature": bool(getattr(cap, "bone_count", 0)), "look": look}


def _no_creature_ok(c: dict, bl: dict) -> bool:
    """A cast that writes no creature, from a capture holding none: Blender made no armature and no MESH object but
    the props' -- both read from Blender's scene (``blender_cast_check``: ``armatures``, ``other_meshes``; a report
    without the latter is no proof). The payload-driven counts (``vertices``, ``meshes``) walk a camera-only
    payload's empty mesh list, so they could not fail here and are not read."""
    return (not bl.get("capture_creature") and not c.get("armatures") and c.get("other_meshes") == []
            and c.get("armature") is None)


def _blender_parts(bl: dict) -> dict:
    """{part: passed} of one Blender run (``_g5_blender``): BLENDER-P's parts (``blender_props.verdict``), G2's
    ``camera`` (its control included), G3's ``creature``, the BUILT add-on imported (``addon``) and -- R5c S6 --
    BLENDER-P's look parts (``blender_look.verdict``, ``look_<part>``: None where this cast has no population for it,
    n/a, never a pass); ``{"run": False}`` where Blender reported nothing."""
    import blender_look as BL
    import blender_props as BP
    import gate_creature as GC
    b = bl["report"]
    if "error" in b:
        return {"run": False}
    g2, control = _g2_blender_ok(b, bl["view"], bl["keys"])
    x = b.get("props_check")
    pv = BP.verdict(x, bl["expect"]) if x is not None else {"props_check": False}
    cre = (_g3_blender_ok(b["creature"], bl["span"], GC) if bl.get("creature", True)
           else _no_creature_ok(b["creature"], bl))
    lv = BL.verdict(b.get("look_check"), bl.get("look")) if bl.get("look") is not None else {}
    return dict(pv, camera=g2 and control, creature=cre, addon=_addon_ok(b),
                **{"look_" + k: v for k, v in lv.items()})


def _all_ok(parts: dict) -> bool:
    """Every part passed or is n/a (None) -- n/a parts are held to the run's rule apart (``_look_blender_never``)."""
    return all(v is not False for v in parts.values())


# ---------------------------------------------------------------- S8: BLENDER-P's per-run control
#: BLENDER-P's CONTROL, once per run with Blender: the cheapest decisive mutation of a written cast -- every prop
#: triangle wound the other way -- imported by the add-on and judged against the FAITHFUL file's payload, must fail
#: this part (S7's offline calibration: ef038 2,956 of 2,956 polygons reversed, Ark 23,509). It runs on the first
#: effect Blender checks whose cast has props, and costs that effect one more Blender import.
BLENDER_CONTROL = ("reversed_indices", "polygons")


def _blender_control(ef: int, p: dict, cap, GP) -> dict:
    """BLENDER-P's per-run CONTROL on one effect -> ``{"ef", "kind", "part", "ran", "failed", "seconds"}``: ``ran``
    False where it could not (nothing to mutate, Blender reported nothing) -- n/a, never a pass."""
    kind, part = BLENDER_CONTROL
    t0 = time.time()
    work = GP.G5_OUT / f"ef{ef:03d}" / "blender_control"
    mp = GP.mutate(p["glb"], kind, work / f"{kind}.glb", cap=cap)
    rec = {"ef": ef, "kind": kind, "part": part, "ran": False, "failed": [], "seconds": 0.0}
    if mp is not None:
        # Import Cast reads the sidecar beside the file (``<stem>.view.json``): the faithful cast's, unchanged
        shutil.copyfile(p["view"], Path(mp).with_name(Path(mp).stem + ".view.json"))
        parts = _blender_parts(_g5_blender(ef, p, cap, GP, glb=mp, work=work))
        rec.update(ran="run" not in parts, failed=sorted(k for k, ok in parts.items() if ok is False))
    rec["seconds"] = round(time.time() - t0, 1)
    return rec


# ---------------------------------------------------------------- R5c S6: BLENDER-P look's per-run CONTROL
def _look_blender_controls(ef: int, p: dict, cap, GP, todo: set) -> list:
    """BLENDER-P look's per-run CONTROLS (``blender_look.LOOK_CONTROLS``) still ``todo`` on one look cast: each
    mutation imported beside the FAITHFUL sidecar (a sidecar mutation -- S8's ``fade_late`` -- beside its own mutated
    one, the glb unchanged), judged against the faithful payload, must fail its look part ->
    the records of those that ran (a mutation with no target here is left for the next effect)."""
    import blender_look as BL
    out = []
    for kind, part in BL.LOOK_CONTROLS:
        if kind not in todo:
            continue
        t0 = time.time()
        work = GP.G5_OUT / f"ef{ef:03d}" / "blender_look_control" / kind
        mp = BL.mutate(p["glb"], kind, work / f"{kind}.glb", cap=cap)
        if mp is None:
            continue
        if kind not in BL.SIDECAR_MUTATIONS:              # S8's fade_late wrote its own (mutated) sidecar
            shutil.copyfile(p["view"], Path(mp).with_name(Path(mp).stem + ".view.json"))
        parts = _blender_parts(_g5_blender(ef, p, cap, GP, glb=mp, work=work))
        if "run" in parts:
            continue
        failed = sorted(k for k, ok in parts.items() if ok is False)
        out.append({"ef": ef, "kind": kind, "part": "look_" + part, "failed": failed,
                    "caught": "look_" + part in failed, "seconds": round(time.time() - t0, 1)})
    return out


# ---------------------------------------------------------------- R5c S6: THE v1 CHECK
#: THE v1 CHECK's control: a 0.9.36 build with Non-Color forced on every cast (THE GAMMA CAST's guard removed)
V1_FORCE = ('    if plan.get("gamma"):', '    if True:                                  # THE v1 CHECK control')


def _addon_0935(work: Path) -> Path | None:
    """0.9.35's add-on code path: ``ADDON_0935_COMMIT``'s ``ff9_mapkit_blender`` (``git archive``), its version
    checked -> the folder Blender's ``sys.path`` takes."""
    import io
    import subprocess
    import tarfile
    dest = Path(work) / "addon_0935"
    if dest.exists():
        shutil.rmtree(dest)
    cp = subprocess.run(["git", "-C", str(_REPO), "archive", ADDON_0935_COMMIT, "ff9mapkit/blender/ff9mapkit_blender"],
                        capture_output=True, timeout=120)
    if cp.returncode != 0:
        return None
    with tarfile.open(fileobj=io.BytesIO(cp.stdout)) as t:
        t.extractall(dest, filter="data")
    root = dest / "ff9mapkit" / "blender"
    if '"version": (0, 9, 35)' not in (root / "ff9mapkit_blender" / "__init__.py").read_text(encoding="utf-8"):
        return None
    return root


def _addon_forced(work: Path) -> Path | None:
    """THE v1 CHECK's control build: the BUILT add-on with Non-Color forced unconditionally."""
    dest = Path(work) / "addon_forced"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(Path(ADDON_DIR), dest)
    so = dest / "ff9mapkit_blender" / "summon_ops.py"
    s = so.read_bytes().decode("utf-8")                         # its line endings kept (a CRLF checkout too)
    if s.count(V1_FORCE[0]) != 1:
        return None
    so.write_bytes(s.replace(V1_FORCE[0], V1_FORCE[1]).encode("utf-8"))
    return dest


def _import_report(glb, addon: Path, work: Path, tag: str) -> dict:
    import json
    import subprocess
    work.mkdir(parents=True, exist_ok=True)
    rj = work / f"import_{tag}.json"
    rj.unlink(missing_ok=True)
    cp = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                         str(Path(__file__).with_name("blender_import_report.py")), "--", str(glb), str(addon),
                         str(rj)], capture_output=True, text=True, timeout=1200)
    (work / f"import_{tag}.log").write_text((cp.stdout or "") + (cp.stderr or ""), encoding="utf-8")
    if cp.returncode != 0 or not rj.is_file():
        return {"error": f"Blender exited {cp.returncode}: {(cp.stderr or cp.stdout)[-600:]}"}
    return json.loads(rj.read_text(encoding="utf-8"))


def _v1_check(ef: int, nolook_glb: Path, work: Path) -> dict:
    """THE v1 CHECK on one ``--no-look`` cast: imported by the BUILT 0.9.36, by 0.9.35's code path and by the
    forced-Non-Color control build, each in a fresh scene -> {"ef", "held", "why", "control_failed", ...}."""
    import blender_look as BL
    t0 = time.time()
    rec = {"ef": ef, "glb": str(nolook_glb), "held": False, "why": [], "control_failed": None, "ran": False}
    old_dir, forced = _addon_0935(work), _addon_forced(work)
    if old_dir is None or forced is None:
        rec["why"] = ["could not make the 0.9.35 code path or the forced build"]
        return rec
    new = _import_report(nolook_glb, Path(ADDON_DIR), work, "0936")
    old = _import_report(nolook_glb, old_dir, work, "0935")
    ctl = _import_report(nolook_glb, forced, work, "forced")
    if any("error" in r for r in (new, old, ctl)):
        rec["why"] = [r["error"] for r in (new, old, ctl) if "error" in r]
        return rec
    rec["ran"] = True
    rec["held"], rec["why"] = BL.v1_verdict(new, old)
    rec["held"] = rec["held"] and tuple(new["addon"]) == tuple(int(x) for x in _build_addon().VERSION.split(".")) \
        and tuple(old["addon"]) == (0, 9, 35)
    held_c, why_c = BL.v1_verdict(ctl, old)
    rec["control_failed"], rec["control_why"] = not held_c, why_c[:3]
    rec.update(images=len(new["images"]), materials=len(new["materials"]), seconds=round(time.time() - t0, 1),
               addons=[new["addon"], old["addon"], ctl["addon"]])
    return rec


def _blender_control_verdict(rec) -> tuple:
    """-> (the control FAILED its part, as it must; it is n/a: never run, or it could not run)."""
    if rec is None or not rec["ran"]:
        return False, True
    return rec["part"] in rec["failed"], False


def _blender_summary(rec: dict) -> str:
    """S7's part of a g5 summary row."""
    if "error" in rec or "objects" not in rec:
        return "Blender FAILED  "
    v = rec["verdict"]
    na = [k[5:] for k, x in v.items() if k.startswith("look_") and x is None]
    return (f"Blender {'ok' if _all_ok(v) else 'FAIL ' + ','.join(k for k, x in v.items() if x is False)} "
            f"({rec['objects']}/{rec['nodes']} objects, world {rec['world_worst']:.1e}, mirrored "
            f"{rec['mirrored'][0]}/{rec['mirrored'][1]}; look {'n/a ' + ','.join(na) if na else 'all parts'})  ")


def _look_blender_print(lc: dict | None, parts: dict) -> dict | None:
    """Print BLENDER-P's look parts of one Blender run -> their compact record."""
    if lc is None:
        print("     look     NO look_check in the report  FAIL")
        return None
    if "error" in lc:
        print(f"     look     the check CRASHED: {lc['error']}  FAIL")
        return {"error": lc["error"]}

    def says(k):
        v = parts.get("look_" + k)
        return "n/a" if v is None else "ok" if v else "FAIL"
    im, uv, col, cull, gr, view = (lc[k] for k in ("images", "uv", "colour", "cull", "graph", "view"))
    print(f"     look     images {im['ok']}/{im['materials']} textured materials (Linear, EXTEND, pixels = the PNG, "
          f"colour space by THE GAMMA CAST), {im['images_found']}/{im['images_written']} pages  {says('images')}"
          + (f"  {im['bad'][:2]}" if im["bad"] else ""))
    print(f"              uv {uv['loops'] - uv['off']}/{uv['loops']} loops = TEXCOORD_0 with v -> 1 - v (worst "
          f"{uv['worst']:.1e})  {says('uv')};  colour {col['loops'] - col['off']}/{col['loops']} loops = Q(COLOR_0) "
          f"(worst {col['worst']:.1e}; Q built in-session, 217 off {lc['q_err217']:.4f})  {says('colour')}")
    print(f"              cull {cull['polygons'] - cull['off'] - cull['unmatched']}/{cull['polygons']} polygons wear their "
          f"triangle's material, culled as written  {says('cull')};  graph {gr['ok']}/{gr['materials']} look materials "
          f"the gate's table's kind {gr['kinds']}  {says('graph')}" + (f"  {gr['bad'][:2]}" if gr["bad"] else ""))
    print(f"              view {view['view_transform']} (want {view['want']}), image colour spaces {view['spaces']}  "
          f"{says('view')}  ({lc['seconds']}s)")
    fd = lc.get("fade") or {}
    if fd:
        print(f"              fade {fd['ok']}/{fd['targets']} rendering objects keyed CONSTANT = the runs of "
              f"{fd['nodes']} node(s) ({fd['keys']} keys; nodes without one {fd['n_nodes_missing']}), "
              f"{fd['look_objects'] - fd['n_no_prop']}/{fd['look_objects']} look objects hold ff9_fade, stray curves "
              f"{fd['n_stray']}; the view layer's evaluated copies hold it "
              f"{fd['look_objects'] - fd['n_no_prop'] - fd.get('n_eval_missing', 0)}/"
              f"{fd['look_objects'] - fd['n_no_prop']} and follow the runs {fd.get('dg_ok')}/{fd.get('dg_targets')} "
              f"(calibrated {fd.get('calibrated')})  {says('fade')}"
              + (f"  {fd['bad'][:2]}" if fd["bad"] else "") + (f"  {fd['dg_bad'][:2]}" if fd.get("dg_bad") else ""))
    fo = lc.get("fold") or {}
    if fo.get("nodes"):
        print(f"              fold {fo['ok']}/{fo['targets']} fold shape keys keyed CONSTANT at the written weights keys "
              f"on {fo['nodes']} node(s) ({fo['keys']} keys; nodes without an object {fo['n_nodes_missing']}), stray "
              f"fold shape keys {fo['stray']}  {says('fold')}" + (f"  {fo['bad'][:2]}" if fo["bad"] else ""))
    return {"images": [im["ok"], im["materials"], im["images_found"], im["images_written"]],
            "uv": [uv["loops"] - uv["off"], uv["loops"], uv["worst"]],
            "colour": [col["loops"] - col["off"], col["loops"], col["worst"]],
            "cull": [cull["polygons"] - cull["off"] - cull["unmatched"], cull["polygons"]],
            "graph": [gr["ok"], gr["materials"], gr["kinds"]], "view": [view["view_transform"], view["spaces"]],
            "fade": [fd.get("ok"), fd.get("targets"), fd.get("nodes"), fd.get("keys"), fd.get("n_no_prop"),
                     fd.get("n_stray"), fd.get("n_eval_missing"), fd.get("dg_ok"), fd.get("calibrated")] if fd else None,
            "fold": [fo.get("ok"), fo.get("targets"), fo.get("nodes"), fo.get("keys"), fo.get("n_nodes_missing"),
                     fo.get("stray")] if fo.get("nodes") else None,
            "q_err217": lc["q_err217"], "seconds": lc["seconds"]}


def _g5_blender_print(ef: int, bl: dict, GP) -> tuple:
    """Print S7's Blender verdict on one effect -> (every part passed, a compact record for g5_props.json)."""
    import blender_props as BP
    import gate_creature as GC
    b = bl["report"]
    if "error" in b:
        print(f"   Blender  FAILED to run: {b['error']}")
        return False, {"error": b["error"]}
    a, pr, pl = b["addon"], b["projection"], b["plain_import"]
    k = a["keys"] or {}
    g2, control = _g2_blender_ok(b, bl["view"], bl["keys"])
    c = b["creature"]
    x, ex = b.get("props_check"), bl["expect"]
    parts = _blender_parts(bl)
    g3 = parts["creature"]
    pv = {kk: v for kk, v in parts.items() if kk not in ("camera", "creature", "addon") and not kk.startswith("look_")}
    good = _all_ok(parts)
    print(f"   Blender  {'PASS' if good else 'FAIL'}  (payload {bl['payload_s']}s, Blender {bl['blender_s']}s; add-on "
          f"{a.get('version')} from {a.get('file')}  {'ok' if parts['addon'] else 'NOT THE BUILD'})")
    print(f"     camera   add-on fps {a['fps']} range {a['frame_range']} camera {a['camera']} det {a['camera_det']:.3f}; "
          f"{k.get('keys')} keys in the action {k.get('interpolations')} ({k.get('non_integer_frames')} off integer "
          f"frames), lens keys {a['lens_keys']}/{bl['keys']}; projection p99 {pr['p99']:.3f} max {pr['max']:.3f} px "
          f"over {pr['points']} points; plain import fps {pl['fps']} range {pl['frame_range']} "
          f"{'differs (good)' if control else 'SAME (bad)'}  {'ok' if g2 and control else 'FAIL'}")
    m = [v for v in c["meshes"].values() if isinstance(v, dict)]
    if not bl.get("creature", True):
        print(f"     creature none written (camera only; the capture holds {'one' if bl.get('capture_creature') else 'none'}"
              f"): Blender made armatures {c.get('armatures')}, other meshes {c.get('other_meshes')}  "
              f"{'ok' if g3 else 'FAIL'}")
    else:
        print(f"     creature armature {c.get('armature')} (of {c.get('armatures')}); {c['vertices']} vertices "
              f"({c['unmatched']} unmatched), worst {100 * c['worst'] / bl['span']:.4f}% of the rest span (need <= "
              f"{100 * GC.G3A_REST:.2f}%; {sum(v['skipped_hidden'] for v in m)} mesh-frames keyed hidden, "
              f"{sum(v.get('skipped_scale0', 0) for v in m)} at scale 0); mirrored det {c.get('mirrored_det')}; flight "
              f"scale undrawn {c.get('hidden_scale')}  {'ok' if g3 else 'FAIL'}")
    if x is None:
        print("     props    NO props_check in the report  FAIL")
        return False, {"verdict": pv}
    v, pg, kk, sk, w = x["vertices"], x["polygons"], x["keys"], x["shape_keys"], x["sweep"]

    def says(part):
        return "ok" if pv[part] else "FAIL"
    print(f"     props    {x['objects']} ff9_prop_ objects for {x['written']} written nodes ({x['n_missing']} missing, "
          f"{x['n_extra']} extra; payload {ex['nodes']})  {says('objects')}")
    print(f"              vertices {v['blender']} = the importer's {v['importer']} (no weld, no drop; written "
          f"{v['written']}), {v['n_off']} nodes off {v['off'][:2] if v['off'] else ''}; rest worst {v['rest_worst']:.2e} "
          f"of the span  {says('vertices')}")
    print(f"              polygons {pg.get('blender', 0)} of {pg.get('written', 0)} written triangles: {pg.get('kept', 0)} "
          f"wound as written, {pg.get('reversed', 0)} reversed, {pg.get('invented', 0)} invented; dropped "
          f"{pg.get('degenerate', 0)} degenerate (no area), {pg.get('duplicate', 0)} repeats and {pg.get('twin', 0)} "
          f"TWINS (Mesh.validate: a side lost), {pg.get('other', 0)} other  {says('polygons')}")
    print(f"              keys     {kk['keys']} on {kk['nodes']} nodes' own slots {kk['interpolations']}, "
          f"{kk['non_integer']} off integer frames, {kk['n_off']} nodes with a channel's count not its own written "
          f"count {kk['off'][:1] if kk['off'] else ''}  {says('keys')}")
    print(f"              shape keys {sk['keys']} on {sk['nodes']} morph nodes -- exploded snapshots, folds (payload {ex['morph_nodes']}) "
          f"{sk['interpolations']}, {sk['non_integer']} off integer, {sk['n_off']} off  {says('shape_keys')}")
    print(f"              sweep    {w['frames']} key frames x {x['written'] - x['multi_bone']} nodes "
          f"= {w['node_keys']} node-keys ({w['seconds']}s): hidden at scale 0 {w['hidden'][0]}/{w['hidden'][1]}, "
          f"shown {w['shown'][0]}/{w['shown'][1]}  {says('hidden')}")
    print(f"                       det > 0 {w['front'][0]}/{w['front'][1]}, MIRRORED det < 0 {w['mirrored'][0]}/"
          f"{w['mirrored'][1]} (payload {ex['mirrored']}), FLATTENED det 0 {w['flattened'][0]}/{w['flattened'][1]} "
          f"(payload {ex['flattened']})  {says('det')}")
    print(f"                       shape keys on the written target {w['weights'][0]}/{w['weights'][1]}, one-hot "
          f"{w['one_hot'][0]}/{w['one_hot'][1]} (payload {ex['weight_keys']})  {says('weights')}")
    kinds = ", ".join(f"{kd} {n} worst {wst:.2e}" for kd, (n, wst) in w["world_by_kind"].items())
    print(f"              world    {w['samples']} sampled node-keys (payload {ex['samples']}): worst {w['world_worst']:.2e}"
          f" of the posed span (need <= {BP.TOL:g}) at {w['world_worst_at']}; {kinds}; {w['world_count_off']} with "
          f"another vertex count; multi-bone {x['multi_bone']} (payload {ex['multi_bone']})  {says('world')}")
    for bad in w["bad"][:4]:
        print(f"                       off: {bad}")
    look = _look_blender_print(b.get("look_check"), parts)
    rec = {"verdict": dict(pv, camera=g2 and control, creature=g3, addon=parts["addon"],
                           **{k: v for k, v in parts.items() if k.startswith("look_")}), "look": look,
           "objects": x["objects"], "nodes": ex["nodes"],
           "vertices": [v["blender"], v["importer"], v["written"]], "rest_worst": v["rest_worst"],
           "polygons": pg, "keys": kk["keys"], "interpolations": kk["interpolations"], "shape_keys": sk["keys"],
           "hidden": w["hidden"], "shown": w["shown"], "mirrored": w["mirrored"], "flattened": w["flattened"],
           "weights": w["weights"], "samples": w["samples"], "world_worst": w["world_worst"],
           "world_by_kind": w["world_by_kind"], "projection_p99": pr["p99"],
           "creature_worst": c["worst"] / bl["span"] if bl.get("creature", True) else None,
           "seconds": bl["blender_s"]}
    return good, rec


# ---------------------------------------------------------------- R5c: the look gates (gate_look.py)
#: the study tests that run every CI-ONLY part and its must-fail control (``gate_look.CI_ONLY``): a name their
#: ``CI_CASES`` does not hold fails the run -- the parts are excused from "every control exercised" only because they run
LOOK_TESTS = Path(__file__).with_name("test_gate_look.py")


def _ci_cases() -> set:
    """The CI-ONLY names ``test_gate_look.py`` covers: its module-level ``CI_CASES`` literal, read without importing
    pytest (``ast.literal_eval``)."""
    import ast
    try:
        tree = ast.parse(LOOK_TESTS.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "CI_CASES" for t in node.targets):
            try:
                return set(ast.literal_eval(node.value))
            except ValueError:
                return set()
    return set()


def _ci_uncovered(GL) -> list:
    return sorted((set(GL.CI_ONLY) | set(GL.CI_ONLY_CONTROLS)) - _ci_cases())


def _sidecar(glb) -> Path:
    glb = Path(glb)
    return glb.with_name(glb.stem + ".view.json")


def _props_version(glb) -> int:
    import json
    try:
        doc = json.loads(_sidecar(glb).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    p = doc.get("props")
    return p.get("version", 0) if isinstance(p, dict) else 0


def _look_cast(glb) -> bool:
    """A cast that writes the props' LOOK: its sidecar holds props v2 (R5c S5), or -- S4, before the sidecar's v2 --
    a ``props.look`` block riding in props v1 (the kit's ``export_cast(look=True)``: ``--look``). A ``--no-look`` /
    R5b cast holds neither."""
    import json
    if _props_version(glb) == 2:
        return True
    try:
        p = json.loads(_sidecar(glb).read_text(encoding="utf-8")).get("props")
    except (OSError, ValueError):
        return False
    return isinstance(p, dict) and isinstance(p.get("look"), dict)


def _look_line(name: str, r: dict) -> str:
    v = r.get("verdict")
    bits = []
    for k in ("rate", "share"):
        if isinstance(r.get(k), float) and not _nan(r[k]):
            bits.append(f"{_pc(r[k])}")
    for k in ("n", "hit", "bar", "pin"):
        if k in r and r[k] is not None:
            bits.append(f"{k} {r[k]:.4g}" if isinstance(r[k], float) else f"{k} {r[k]}")
    return f"   {name:13s} {v:7s} " + ", ".join(bits)


def _look_print(ef: int, r: dict, GL, *, what: str = "the written cast") -> None:
    """Print one gate_look result."""
    ins, pop = r["instrument"], r["populations"]
    print(f"   LOOK  ef{ef:03d} ({what}, {r['mode']}; {r['seconds']}s, native {r['native_s']}s)")
    print(f"   instrument    {ins['verdict']:7s} exact {ins['exact']}/{ins['cand']} G5c-p candidates = "
          f"{_pc(ins['share'])} (pin {_pc(ins['pin'])}); control +1 px {_pc(ins['nudge'])} (need <= "
          f"{_pc(GL.NUDGE_EXACT_MAX)})  {ins['nudge_verdict']}  -> the gate "
          + ("holds" if r["gate"]["ok"] else "n/a (no candidate): this cast is n/a, never a pass" if r["gate"]["na"]
             else f"DRIFTED ({', '.join(r['gate']['problems'])}): this cast FAILS"))
    print(f"   populations   look {pop['look_face_draws']} / grey {pop['grey_face_draws']} face-draws; faces "
          f"{pop['faces']}")
    for label, parts in (("written", r.get("parts")), ("gate's own", r.get("standin"))):
        if not parts:
            continue
        print(f"   -- {label}: " + "  ".join(f"{k} {v['verdict']}" for k, v in parts.items()))
        for k, v in parts.items():
            print(_look_line(k, v))
            if k == "G5g-class":
                print("                 " + ", ".join(f"{a} {b['verdict']} ({b.get('hit')}/{b.get('n')})"
                                                      for a, b in v["parts"].items()))
            if k == "G5g-grey":
                print(f"                 (a) {v['a']['verdict']} {v['a']['drawn']}/{v['a']['unbound']} unbound faces "
                      f"drawn; (b) {v['b']['verdict']} iff {v['b']['iff']}/{v['b']['faces']}, routes "
                      f"{v['b']['routes_hit']}/{v['b']['routes']} {v['b']['kinds']} (gate-exact, the fallback's: "
                      f"{v['b'].get('routes_fallback', 0)})")
            if k == "G5g-dev" and "gate" in v:
                print(f"                 gate {v['gate']} sidecar {v.get('sidecar')}")
            if k == "G5f":
                print(f"                 {v.get('judged', 0)} images judged, {v.get('na', 0)} n/a, "
                      f"{v.get('n_missing', 0)} gate-modal bindings without an image {v.get('missing') or ''}")
            if k == "G5h" and v.get("quads"):
                print(f"                 {v['quads']} fold quad-nodes: {v['drawn']} of {v['n']} scored quad-keys drawn "
                      f"({v['drawn_second']} with an informative second triangle, {v['drawn_second_back']} of them "
                      f"back by the written winding), {v['moved_late']} whose weight changed from the key before; set "
                      f"aside {v['set_aside']} ({v['sliver_off']} slivers off; contested -- THE ALIAS COUNT -- "
                      f"{v.get('contested_collapsed', 0)} of them written collapsed)"
                      + (f"; off {v['off'][:3]}" if v["off"] else ""))
            if k == "G5c-b" and v.get("set_aside"):
                print(f"                 set aside, divergent (C_B_DIV_MAX {GL.C_B_DIV_MAX} px; faces / would-be hits): "
                      + ", ".join(f"{c} {a['faces']}/{a['hits']}" for c, a in v["set_aside"].items()))
    if r.get("controls"):
        print("   -- controls (each must fail): " + "  ".join(f"{k} {v['verdict']}" for k, v in r["controls"].items()))
        fc = [(k, v) for k, v in r["controls"].items() if k.startswith("G5g-fade.")]
        if fc:
            print("      G5g-fade controls (share; native capacity, n/a under "
                  f"{_pc(GL.FADE_CAPACITY)}): " + ", ".join(f"{k[9:]} {v['verdict']} {_pc(v.get('share'))} "
                                                           f"({_pc(v.get('capacity'))} moved)" for k, v in fc))


#: LOOK_CONTROL, once per run like BLENDER_CONTROL: the first effect of the run with a non-empty look population AND
#: a non-empty G5c-b population -- its ``--no-look`` cast (the v1 cast this run wrote: the kit's export with the
#: look off, R5b's bytes, S4) -- judged by gate_look must FAIL these parts and PASS those; passing a look part fails the run
#: (exit 1), never running is n/a (exit 2). ef429 (all 72 faces 15bpp-native: an empty look population) can never be
#: its effect, nor ef227 (no single-sided face shown back that is seen, informative and not divergent: G5c-b n/a, so
#: its required PASS could not fail) -- under the default ``--ef`` and mutation effects the control runs on ef186
#: (G5c-b 0 / 5,228, S1).
LOOK_CONTROL = ("G5g-bind/uv/class/colour/grey(a), G5f must FAIL", "G5c-b, G5d-a must PASS")


def _look_verdict(r: dict) -> tuple[bool, bool]:
    """One gate_look record -> (good, n/a). THE INSTRUMENT judges the gate: drifted (under its pin, or its +1 px
    control matching) the record is NOT good whatever its parts say -- exit 1, loud; with no candidate at all it is
    n/a (exit 2) where its parts hold, never a pass."""
    g = r["gate"]
    if g["na"]:
        return g["parts_ok"], True
    return bool(r["passed"]) and g["ok"], False


def _look_control(ef: int, p: dict, cap, GL, grey_glb=None) -> dict | None:
    """LOOK_CONTROL on one effect -> its gate_look record, or None where it cannot run here (no props, a refused
    mesh, an empty look population, an empty G5c-b population, no grey cast: a look cast, :func:`_look_cast`,
    in its place). ``grey_glb``: the effect's ``--no-look`` re-export (from R5c S6 the export's default writes the
    look, so the grey cast is that one); without it, the written cast itself."""
    glb = Path(grey_glb) if grey_glb is not None else p.get("glb")
    if "missing" in p or p["map"].get("refused") or glb is None or _props_version(glb) != 1 or _look_cast(glb):
        return None
    r = GL.run(cap, glb, mode="control")
    if r["empty_look"]:
        print(f"   LOOK_CONTROL ef{ef:03d}: an empty look population -- tried on the next effect")
        return None
    if not r["parts"]["G5c-b"].get("n"):
        print(f"   LOOK_CONTROL ef{ef:03d}: an empty G5c-b population (its PASS could not fail) -- tried on the next "
              f"effect")
        return None
    return r


def _look_run_checks(look_rows, GL) -> tuple[bool, bool, list]:
    """R5b's run rules on the look casts judged (v2): every part scored (not n/a) and every control exercised (it
    failed) on some effect -- the run-level controls fail on >= 1 effect -- and every CI-ONLY name covered by the
    study tests. -> (ok, n/a, the reasons)."""
    why = []
    if not look_rows:
        return True, False, []
    def parts_of(r):                        # a grey-mode row (S1) is judged by THE GATE'S OWN CAST
        return r.get("standin") or r.get("parts") or {}
    scored = {k for _ef, r in look_rows for k, v in parts_of(r).items() if v["verdict"] in (GL.PASS, GL.FAIL)}
    fails = {k for _ef, r in look_rows for k, v in r["controls"].items() if v["verdict"] == "fails"}
    ci = {k for _ef, r in look_rows for k, v in r["controls"].items() if v["verdict"] == GL.CI}
    never_parts = sorted(set(GL.LOOK_PARTS) - scored)
    never_ctl = sorted(set(GL.CONTROLS) - fails - ci)
    if look_rows and all(r.get("mode") == "grey" for _ef, r in look_rows):
        # S1's grey casts (g5look): neither R5b's cast nor THE GATE'S OWN CAST writes a fold (R5c S9's G5h reads the
        # writer's fold quads) -- G5h is a look cast's part, judged by g5 on the written look casts
        never_parts = [k for k in never_parts if k != "G5h"]
        never_ctl = [k for k in never_ctl if not k.startswith("G5h.")]
    unc = _ci_uncovered(GL)
    na = False
    if never_parts:
        why.append("parts never scored (n/a on every effect): " + ", ".join(never_parts))
        na = True
    if never_ctl:
        why.append("controls never exercised: " + ", ".join(never_ctl))
        na = True
    if unc:
        why.append("CI-ONLY names test_gate_look.py's CI_CASES do not cover: " + ", ".join(unc))
    return not unc, na, why


def g5look(efs, casts: Path | None = None, out: Path | None = None, nolook: Path | None = None) -> int:
    """S1 (``view_gates g5look``): R5b's WRITTEN grey casts judged by gate_look -- every look part must FAIL on them
    (no images, extras, uv, COLOR_0; the populations are native, so they score 0, never n/a), but ef429's bind / uv /
    class (an empty look population: n/a) -- G5c-b and G5d-a PASS (G5c-b n/a where its own population is empty, never
    a pass: ef227, ef429; it must pass on another effect); and THE GATE'S OWN CAST judged on each (every part
    passes: the bars' basis) with every control, which must fail. A LOOK cast (:func:`_look_cast`: props v2, or S4's ``--look`` block) is judged as written instead.
    ``nolook``: the folder of the same casts' ``--no-look`` re-exports, whose sidecars G5d-b (carry) holds a look
    cast's ``draws`` block equal to (without it G5d-b is n/a, never a pass). The captures are reused, never made
    (exit 2 without one). Output ``g5_look.json``."""
    import json
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_look as GL
    import gate_props as GP
    casts = Path(casts) if casts else GP.R5B_OUT
    out = Path(out) if out else (GP.G5_OUT if GP.baseline_guard(casts) else casts)   # never into R5b's folder
    why = GP.baseline_guard(out)
    if why is not None:
        print(f"G5look: {why} -- REFUSED")
        return 2
    ok, missing = True, False
    rows, look_rows = [], []
    t0 = time.time()
    for ef in efs:
        cap_path = GP.OUT / f"ef{ef:03d}" / f"ef{ef:03d}_r0_player.ff9cast"
        glb = casts / f"ef{ef:03d}" / f"ef{ef:03d}_r0_player_cast.glb"
        if not cap_path.is_file() or not glb.is_file():
            print(f"G5look ef{ef:03d}: INPUT MISSING -- {cap_path if not cap_path.is_file() else glb}")
            missing = True
            continue
        from ff9mapkit.sfxhost import capture as CAP
        cap = CAP.read(cap_path)
        mode = "look" if _look_cast(glb) else "grey"
        nl = Path(nolook) / f"ef{ef:03d}" / f"ef{ef:03d}_r0_player_cast.view.json" if nolook else None
        if mode == "look" and nl is not None and not nl.is_file():
            print(f"G5look ef{ef:03d}: no --no-look sidecar at {nl} -- G5d-b n/a")
        r = GL.run(cap, glb, mode=mode, no_look_sidecar=nl if mode == "look" else None)
        _look_print(ef, r, GL, what="R5b's grey cast" if mode == "grey" else "the written look cast")
        if mode == "grey":
            print(f"   grey cast: every look part fails (n/a only as the populations allow), G5c-b and G5d-a pass "
                  f"-> {'as it must' if r['grey_ok'] else 'NOT: ' + ', '.join(r['grey_off'])}")
            print(f"   the gate's own cast: every part passes -> {'yes' if not r['standin_failed'] else 'NO: ' + ', '.join(r['standin_failed'])}"
                  f"; controls that PASSED {r['controls_passed'] or 'none'}")
        good, na = _look_verdict(r)                   # the instrument enforced: drifted FAILS, none n/a
        missing |= na
        ok &= good
        rows.append((ef, r))
        look_rows.append((ef, r))
        sys.stdout.flush()
    rc_ok, rc_na, why = _look_run_checks(look_rows, GL)
    # the run-level controls: each must fail on >= 1 effect
    for name in GL.RUN_LEVEL_CONTROLS:
        hits = [ef for ef, r in rows if r["controls"].get(name, {}).get("verdict") == "fails"]
        print(f"G5look run-level control {name}: fails on {hits or 'NO effect'}")
        if rows and not hits:
            missing = True
    # the grey casts' G5c-b: n/a where its population is empty (never a pass), so it must PASS on >= 1 effect
    grey_rows = [(ef, r) for ef, r in rows if r["mode"] == "grey"]
    if grey_rows:
        cb = {v: [ef for ef, r in grey_rows if r["parts"]["G5c-b"]["verdict"] == v] for v in (GL.PASS, GL.NA)}
        print(f"G5look grey casts' G5c-b: passes on {cb[GL.PASS] or 'NO effect'}; n/a (an empty population) on "
              f"{cb[GL.NA] or 'none'}")
        if not cb[GL.PASS]:
            missing = True
    for w in why:
        print("G5look " + w)
    ok &= rc_ok
    missing |= rc_na
    out.mkdir(parents=True, exist_ok=True)
    (out / "g5_look.json").write_text(json.dumps({f"ef{ef:03d}": GL.jsonable(r) for ef, r in rows}, indent=1),
                                      encoding="utf-8")
    verdict = "PASS" if ok and not missing else "FAIL" if not ok else "INPUT MISSING / n/a"
    print(f"G5look {verdict} in {time.time() - t0:.0f}s -> {out / 'g5_look.json'}")
    return 0 if ok and not missing else 1 if not ok else 2


def blender_r(work: Path) -> dict:
    """BLENDER-R once per run (``blender_render.run``: the synthetic cast through THE BUILD, EEVEE F12 against THE
    TRUTH, every control) -> its record with ``ok`` / ``na``; printed."""
    import blender_render as BR
    rr = BR.run(Path(work), BLENDER, Path(ADDON_DIR))
    if rr.get("na") or not rr.get("cells"):
        print(f"G5 BLENDER-R  n/a -- {'; '.join(rr.get('why') or ['did not run'])}")
        rr["na"] = True
        return rr
    st = rr.get("settings", {})
    print(f"G5 BLENDER-R  {'PASS' if rr['passed'] else 'FAIL'}: the synthetic cast through add-on {rr.get('addon')} "
          f"({st.get('engine')} {st.get('size')}, {st.get('samples')} samples, filter {st.get('filter_size')}, "
          f"{st.get('view_transform')}; {rr.get('seconds')}s) -- worst |render - truth| on non-seam pixels "
          f"(bar {BR.BAR:g}; knee and minified against the viewer's own truth; THE DITHER's pixels within "
          f"{BR.DITHER_BAR:g}, their mean within {BR.BAR:g}):")
    print("              " + ", ".join(f"{c} {v['worst']:.5f} ({v['over']} over / {v['judged']})"
                                      for c, v in rr["cells"].items() if v["worst"] is not None))
    print("              THE DITHER (dithered px: worst, p99, worst channel mean): " + ", ".join(
        f"{c} {v['dither_px']} px {v['dither_worst']:.4f} / {v['dither_p99']:.4f} / {v['dither_bias']:.5f}"
        for c, v in rr["cells"].items() if v.get("dither_px")))
    print("              THE EQUATION RENDER (textured OPA BLENDED, every pixel at the bar): " + ", ".join(
        f"{c} {v['worst']:.5f} ({v['over']} over)" for c, v in (rr.get("equation") or {}).items()
        if c in ("ramp", "opa_cutout", "knee", "occluded") and v["worst"] is not None))
    print(f"              magnified px per texel {rr.get('magnification')}; materials' written vscale against "
          f"raster's: {rr.get('vscale_written')}")
    for k, v in rr["controls"].items():
        print(f"G5 BLENDER-R  control {k} ({BR.CONTROLS.get(k, '')}): {'fails (good)' if v['failed'] else 'PASSES (bad)'}"
              f"  {({kk: vv for kk, vv in v.items() if kk != 'failed'})}")
    if rr["why"]:
        print("G5 BLENDER-R  " + "; ".join(rr["why"]))
    return rr


def _look_blender_run(rows, recs: list, todo: set, v1: dict | None, BL) -> tuple[bool, bool]:
    """The run's rules for BLENDER-P's look (R5c S6) -> (ok, n/a): every look part scored (passed) on >= 1 effect --
    never n/a everywhere; every per-run look control ran and FAILED its part; THE v1 CHECK ran, held, and its
    forced-Non-Color control failed it."""
    ok, na = True, False
    scored = {k for _ef, p, _g in rows for k, v in ((p.get("blender") or {}).get("verdict") or {}).items()
              if k.startswith("look_") and v is True}
    never = sorted(set("look_" + k for k in BL.PARTS) - scored)
    if never:
        na = True
        print(f"G5 BLENDER-P look  parts never scored (n/a on every effect): {', '.join(never)}")
    else:
        print(f"G5 BLENDER-P look  every part scored on some effect ({', '.join(BL.PARTS)})")
    for kind, part in BL.LOOK_CONTROLS:
        rec = next((r for r in recs if r["kind"] == kind), None)
        if rec is None:
            na = True
            print(f"G5 BLENDER-P look  control {kind} n/a -- no effect of the run gave it a target")
            continue
        ok &= rec["caught"]
        print(f"G5 BLENDER-P look  control {kind} on ef{rec['ef']:03d}: {part} "
              f"{'fails (good)' if rec['caught'] else 'PASSES (bad)'}")
    if v1 is None or not v1.get("ran"):
        na = True
        print("G5 THE v1 CHECK  n/a -- " + ("no effect of the run had a --no-look cast with a creature" if v1 is None
                                           else "; ".join(v1["why"][:2])))
    else:
        ok &= bool(v1["held"]) and bool(v1["control_failed"])
        print(f"G5 THE v1 CHECK  on ef{v1['ef']:03d}: {'holds' if v1['held'] else 'DOES NOT HOLD'}; Non-Color forced "
              f"{'fails it (good)' if v1['control_failed'] else 'PASSES it (bad)'}")
    return ok, na


def _never(rows, exercised: set, GP) -> list:
    """The controls (and, when any effect ran mutations, the mutations) no effect of the run exercised: a run
    with any is n/a (exit 2), never a pass."""
    want = set(R5B_CONTROLS)
    if any(p.get("mutations") for _ef, p, _g in rows):
        want |= {"mutation " + k for k in GP.MUTATIONS}
    return sorted(want - exercised)


def g5(efs, recapture: bool = False, mutations=None, props: bool = True, blender: bool = True) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_props as GP
    why = GP.baseline_guard(GP.G5_OUT)                            # the R5c review: never over R5b's stored casts
    if why is not None:
        print(f"G5: {why} -- REFUSED")
        return 2
    if not GAME.is_dir():
        print("G5: no FF9 install at %s -- MISSING" % GAME)
        return 2
    blender = blender and props
    if blender and not BLENDER.is_file():
        print(f"G5 Blender: no Blender at {BLENDER} -- MISSING")
        return 2
    if blender:                                                  # R5c S6: the Blender runs import THE BUILD
        got, ver = use_built_addon(GP.G5_OUT / "_addon")
        if got is None:
            print(f"G5 Blender: {ver} -- MISSING")
            return 2
        print(f"G5 Blender: the add-on build {ver} (its zip checked against the source and extracted to {got})")
    import blender_look as BL
    look_todo = {k for k, _p in BL.LOOK_CONTROLS}                # BLENDER-P look's per-run controls still to run
    look_ctl_recs, v1 = [], None
    from ff9mapkit.summons.view import cast as CAST
    cache = G2_OUT / "plugin-cache"
    mutations = GP.MUTATION_EFFECTS if mutations is None else mutations
    efs = list(efs)
    order = _schedule(efs, mutations)
    filling = any(ef in mutations for ef in efs)                 # THE MUTATION FILL: only where mutations run
    if props and order != efs:
        print(f"G5 gates the run's mutation effects first ({', '.join(str(e) for e in order if e in mutations)}), "
              f"then the rest as given: THE MUTATION FILL is order-free")
    ok, missing = True, False
    rows = []
    exercised: set = set()
    bl_ctl = None                                                # BLENDER-P's per-run control, once it has run
    import gate_look as GL
    look_ctl, look_rows = None, []                               # R5c: LOOK_CONTROL and the look casts judged
    t_all = time.time()
    for ef in order:
        try:
            r = GP.one(ef, GAME, cache, recapture)
        except GP.NoCapture as e:
            print(f"G5 ef{ef:03d}: INPUT MISSING -- {e}")
            missing = True
            continue
        a, b, j, m = r["g5a"], r["g5b"], r["geom_join"], r["measure"]
        ctl_share = a["ctl_in"] / max(a["ctl_n"], 1)
        ga = a["n"] > 0 and a["inside"] == a["n"] and a["unknown"] == 0 and a["no_start_rows"] == 0 \
            and a["halves"] == 2 and ctl_share <= GP.G5A_CTL_MAX
        gb = b["rows"] > 0 and b["equal"] == b["rows"] and (b["moves"] == 0 or b["ctl_differs"] > 0)
        # the slot reads are real: some slot drew a GEOM, and every GEOM read joins a container GEOM's header
        gr = m["slots_with_geom"] > 0 and j.get("records", 0) > 0 and j.get("sig_none", 0) == 0
        good = ga and gb and gr
        print("G5 ef%03d  R5a %s  (%s)" % (ef, "PASS" if good else "FAIL", "capture reused" if r["reused"] else
                                           "captured in %ss, %.1f MB" % (m["seconds"], m["bytes"] / 1e6)))
        print("   G5a  %d/%d packets inside their tick's arena (%d unknown, %d rows with no arena, %d halves)  %s"
              % (a["inside"], a["n"], a["unknown"], a["no_start_rows"], a["halves"], "PASS" if ga else "FAIL"))
        print("        control, the other half: %d/%d inside (%.2f%%)  %s"
              % (a["ctl_in"], a["ctl_n"], 100 * ctl_share, "fails (good)" if ctl_share <= GP.G5A_CTL_MAX
                 else "PASSES (bad)"))
        print("   G5b  replay = run on %d/%d frames  %s" % (b["equal"], b["rows"], "PASS" if gb else "FAIL"))
        if b["moves"]:
            print("        control, moves dropped (%d moves, first on row %s): differs on %d frames  %s"
                  % (b["moves"], b["first_move_row"], b["ctl_differs"],
                     "fails (good)" if b["ctl_differs"] else "PASSES (bad)"))
        else:
            print("        control: this effect moves nothing -- the control cannot fail here (n/a)")
        print("   GEOMs  %d in memory: header joins %s; vertex pool joins %s  %s"
              % (j.get("records", 0), {k: v for k, v in j.items() if k.startswith("sig")},
                 {k: v for k, v in j.items() if k.startswith("pool")},
                 "PASS" if gr else "FAIL (no slot drew a GEOM, or a GEOM read joins no container header)"))
        print("   size   %d rows, %d prims, %d gap bytes, %d slot rows (max %d active, %d with a GEOM, %d with "
              "the last draw in the arena), %d uploads (%d bytes), view words %d (moved inside a tick: %d)"
              % (m["rows"], m["prims"], m["gap_bytes"], m["effslot_rows"], m["max_active"], m["slots_with_geom"],
                 m["m_in_arena"], m["uploads"], m["upload_bytes"], m["views"], m["view_moved_in_tick"]))
        print("   VRAM   %s" % m["vram_ops"])
        ok &= good
        if props:
            kinds = ef in mutations
            if not kinds and filling:                            # every mutation effect has run (``_schedule``)
                kinds = _fill(exercised, GP)
                if kinds:
                    print(f"   R5b  THE MUTATION FILL: {', '.join(kinds)} -- n/a on every mutation effect of the run, "
                          f"tried here")
            p = GP.props_one(ef, r["path"], r["cap"], mutations=kinds)
            good_b, na = _r5b(ef, p, GP)
            p["na"] = na                                          # an effect left n/a is never a PASS row
            # R5c S6: the export's default writes the LOOK; its --no-look re-export (R5b's grey cast, byte for byte) is
            # LOOK_CONTROL's grey cast, G5d-b's carried draws and THE v1 CHECK's cast
            nl_glb = None
            if "missing" not in p:
                t_nl = time.time()
                try:
                    nl_glb = Path(CAST.export_cast(r["path"], out=GP.G5_OUT / "nolook" / f"ef{ef:03d}",
                                                   look=False)["glb"])
                    p["nolook"] = {"glb": str(nl_glb), "seconds": round(time.time() - t_nl, 1)}
                except CAST.CastError as e:
                    print(f"   --no-look re-export FAILED: {e}")
                    p["nolook"] = {"error": str(e)}
                    ok = False
            if blender and "missing" not in p:
                good_bl, p["blender"] = _g5_blender_print(ef, _g5_blender(ef, p, r["cap"], GP), GP)
                good_b &= good_bl
                if look_todo and _look_cast(p["glb"]) and "error" not in p["blender"]:
                    for rec in _look_blender_controls(ef, p, r["cap"], GP, look_todo):
                        look_todo.discard(rec["kind"])
                        look_ctl_recs.append(rec)
                        print(f"   Blender  LOOK CONTROL {rec['kind']} imported, judged against the faithful payload: "
                              f"fails {','.join(rec['failed']) or 'NOTHING'} -- {rec['part']} "
                              f"{'among them, fails (good)' if rec['caught'] else 'NOT among them, PASSES (bad)'}"
                              f"  (+{rec['seconds']}s)")
                if v1 is None and nl_glb is not None and getattr(r["cap"], "bone_count", 0):
                    v1 = _v1_check(ef, nl_glb, GP.G5_OUT / f"ef{ef:03d}" / "v1_check")
                    print(f"   THE v1 CHECK on ef{ef:03d}'s --no-look cast (0.9.36 against 0.9.35's code path, "
                          f"{v1.get('images', 0)} images, {v1.get('materials', 0)} materials): "
                          + ("holds" if v1["held"] else f"DOES NOT HOLD {v1['why'][:3]}")
                          + "; control (Non-Color forced): "
                          + ("fails (good)" if v1["control_failed"] else "PASSES (bad)" if v1["ran"] else "n/a")
                          + f"  (+{v1.get('seconds', 0)}s)")
                if bl_ctl is None and p["map"]["nodes"] > 0 and not p["map"].get("refused") \
                        and "error" not in p["blender"]:
                    rec = _blender_control(ef, p, r["cap"], GP)
                    caught, ctl_na = _blender_control_verdict(rec)
                    print(f"   Blender  CONTROL ({rec['kind']} imported, judged against the faithful file's payload): "
                          + ("could not run -- tried on the next effect" if ctl_na else
                             f"fails {','.join(rec['failed']) or 'NOTHING'} -- {rec['part']} "
                             f"{'among them, ' + 'fails (good)' if caught else 'NOT among them, PASSES (bad)'}")
                          + f"  (+{rec['seconds']}s)")
                    if not ctl_na:
                        bl_ctl = rec
                    p["blender_control"] = rec
            # ---- R5c: the look gates on a look cast (props v2), and LOOK_CONTROL once per run
            if "missing" not in p and _look_cast(p["glb"]):
                nl_side = _sidecar(nl_glb) if nl_glb is not None else None
                lr = GL.run(r["cap"], p["glb"], mode="look", no_look_sidecar=nl_side)
                _look_print(ef, lr, GL)
                good_l, na_l = _look_verdict(lr)          # the instrument enforced: drifted FAILS, none n/a
                print(f"   LOOK  {'n/a' if na_l and good_l else 'PASS' if good_l else 'FAIL'}"
                      + (f" (failed {lr['failed']}, controls that passed {lr['controls_passed']})" if not lr["passed"]
                         else ""))
                good_b &= good_l
                na |= na_l
                p["na"] = na
                look_rows.append((ef, lr))
                p["look"] = {"passed": lr["passed"], "parts": GL.summary(lr["parts"])}
            if look_ctl is None:
                lc = _look_control(ef, p, r["cap"], GL, grey_glb=nl_glb)
                if lc is not None:
                    look_ctl = lc
                    good_lc, nf, np_ = lc["passed"], lc["not_failed"], lc["not_passed"]
                    print(f"   LOOK_CONTROL ({LOOK_CONTROL[0]}; {LOOK_CONTROL[1]}) on R5b's grey cast: "
                          + "  ".join(f"{k} {v['verdict']}" for k, v in lc["parts"].items())
                          + ("  as it must" if good_lc else
                             f"  NOT: {nf} did not fail, {np_} did not pass") + f"  ({lc['seconds']}s)")
            ok &= good_b
            missing |= na
            rows.append((ef, p, good_b))
            exercised |= _exercised(ef, p, GP)
        sys.stdout.flush()
    if props and blender:
        caught, ctl_na = _blender_control_verdict(bl_ctl)
        if ctl_na:
            missing = True
            print("G5 BLENDER-P  control n/a -- no effect with props ran it (a run with Blender must show it fail)")
        else:
            ok &= caught
            print(f"G5 BLENDER-P  control on ef{bl_ctl['ef']:03d}: {bl_ctl['kind']} fails "
                  f"{','.join(bl_ctl['failed']) or 'NOTHING'}  {'fails (good)' if caught else 'PASSES (bad)'}  "
                  f"(+{bl_ctl['seconds']}s)")
        b_ok, b_na = _look_blender_run(rows, look_ctl_recs, look_todo, v1, BL)
        ok &= b_ok
        missing |= b_na
        rr = blender_r(GP.G5_OUT / "blender_r")
        ok &= rr["ok"]
        missing |= rr["na"]
        GP.G5_OUT.mkdir(parents=True, exist_ok=True)
        (GP.G5_OUT / "blender_look.json").write_text(__import__("json").dumps(
            {"controls": look_ctl_recs, "v1_check": v1, "blender_r": rr}, default=str, indent=1), encoding="utf-8")
    if props:
        if look_ctl is None:
            missing = True
            print("G5 LOOK_CONTROL  n/a -- no effect of the run with a grey cast and a non-empty look population ran it")
        else:
            good_lc, na_lc = _look_verdict(look_ctl)                 # the instrument enforced here too
            ok &= good_lc
            missing |= na_lc
            print(f"G5 LOOK_CONTROL  on ef{look_ctl['ef']:03d}: "
                  + ("every named look part fails and G5c-b / G5d-a pass (good)" if look_ctl["passed"] else
                     f"NOT AS IT MUST BE: {look_ctl['not_failed']} did not fail, {look_ctl['not_passed']} did not pass"))
        if look_rows:
            lr_ok, lr_na, why = _look_run_checks(look_rows, GL)
            for name in GL.RUN_LEVEL_CONTROLS:
                hits = [ef for ef, lr in look_rows if lr["controls"].get(name, {}).get("verdict") == "fails"]
                print(f"G5 LOOK  run-level control {name}: fails on {hits or 'NO effect'}")
                lr_na |= not hits
            for w in why:
                print("G5 LOOK  " + w)
            ok &= lr_ok
            missing |= lr_na
        else:
            print("G5 LOOK  no cast of this run writes a look (props v1): the look gates judged LOOK_CONTROL alone")
        import json as _json
        GP.G5_OUT.mkdir(parents=True, exist_ok=True)
        (GP.G5_OUT / "g5_look.json").write_text(_json.dumps(
            {"look_control": GL.jsonable(look_ctl)} | {f"ef{ef:03d}": GL.jsonable(lr) for ef, lr in look_rows},
            indent=1), encoding="utf-8")
    if rows:
        rows.sort(key=lambda x: efs.index(x[0]))                 # the summary in the order given
        never = _never(rows, exercised, GP)
        if never:
            missing = True
            print(f"G5 R5b  controls never exercised in this run (n/a -- a run must show each fail): {', '.join(never)}")
        else:
            print(f"G5 R5b  every control exercised on some effect of the run ({len(exercised)})")
        import json
        GP.G5_OUT.mkdir(parents=True, exist_ok=True)
        (GP.G5_OUT / "g5_props.json").write_text(json.dumps(
            {f"ef{ef:03d}": dict(p, passed=good_b and not p.get("na")) for ef, p, good_b in rows}
            | {"blender_control": bl_ctl},
            default=str, indent=1), encoding="utf-8")
        print("G5 R5b summary  (G5c-p 1px/2px, divergent, fold split, G5c-k min, G5c-o, mirrored, G5c-v worst, G5e-p "
              "deficit/key, G5e-c, nudge, stale-6, wrong GEOM survivors, tick-wide doubles, seconds)")
        for ef, p, good_b in rows:
            if "missing" in p:
                print(f"   ef{ef:03d}  INPUT MISSING")
                continue
            c = p["ctl"]
            print(f"   ef{ef:03d}  {_pc(p['p1'])} / {_pc(p['p2'])}  div {_pc(p['div1'])}  fold {_pc(p['fold'])}  "
                  f"k {p['k_min']:.3f}  "
                  f"o {_pc(p['o'])}  mir {p['o_mirrored'][0]}/{p['o_mirrored'][1]}  v {_pc(p['v_worst'])}  e-p {p['e_deficit']}/{p['e_key_max']}  "
                  f"e-c {_pc(p['e_c']['rate'])}  nudge {_pc(c['nudge'])}  stale {_pc(c['stale'])}  "
                  f"wrong {c['wrong'][0]}/{c['wrong'][1]}  tick-wide {p['e_x_ctl']['double']}  {p['seconds']}s  "
                  + (_blender_summary(p["blender"]) if "blender" in p else "")
                  + ("FAIL" if not good_b else "n/a" if p.get("na") else "PASS"))
    verdict = "PASS" if ok and not missing else "FAIL" if not ok else "INPUT MISSING / n/a"
    print(f"G5 {verdict} in {time.time() - t_all:.0f}s")
    return 0 if ok and not missing else 1 if not ok else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="gate", required=True)
    p0 = sub.add_parser("g0", help="R0: the textured quad fan on real creature exports")
    p0.add_argument("--ef", default=",".join(str(e) for e in G0_DEFAULT))
    p2 = sub.add_parser("g2", help="R2: the cast camera (capture, export, read back) + Blender import")
    p2.add_argument("--ef", default=",".join(str(e) for e in G2_DEFAULT))
    p2.add_argument("--no-blender", action="store_true")
    p3 = sub.add_parser("g3", help="R3: the creature (G3a-d on the written cast) + Blender, end to end")
    p3.add_argument("--ef", default="227,186,179,38,251,381")
    p3.add_argument("--no-blender", action="store_true")
    p5 = sub.add_parser("g5", help="R5: the props (R5a: G5a the arena, G5b the VRAM replay, the GEOM reads; "
                                   "R5b: G5c / G5e on the written cast, their controls and mutations)")
    p5.add_argument("--ef", default="211,227,429,186,179,38,251,261,381")
    p5.add_argument("--recapture", action="store_true",
                    help="capture again (never done otherwise: a missing capture is an input missing)")
    p5.add_argument("--mutations", default=None,
                    help="the effects the written-file mutations run on (default 227,38,186; '' for none)")
    p5.add_argument("--no-props", action="store_true", help="R5a's gates only")
    p5.add_argument("--no-blender", action="store_true",
                    help="skip S7's BLENDER-P (the written cast imported by the add-on in Blender 5.1, per effect)")
    p5.add_argument("--out", default=None,
                    help="where the run writes its casts, Blender reports and JSON (default: gate_props.G5_OUT, "
                         "the r5c folder; never R5b's stored r5b casts)")
    pl = sub.add_parser("g5look", help="R5c S1: R5b's written grey casts judged by gate_look (every look part must "
                                       "fail), the gate's own cast judged (every part passes) and every control")
    pl.add_argument("--ef", default="211,227,429,186,179,38,251,261,381")
    pl.add_argument("--casts", default=None, help="the folder of written casts (default: R5b's r5b folder)")
    pl.add_argument("--out", default=None, help="where g5_look.json goes (default: the casts folder; "
                                                       "gate_props.G5_OUT for R5b's stored casts, never written)")
    pl.add_argument("--nolook", default=None, help="the folder of the casts' --no-look re-exports (G5d-b's carry)")
    a = ap.parse_args(argv)
    if a.gate == "g0":
        return g0([int(t) for t in a.ef.split(",") if t.strip()])
    if a.gate == "g2":
        return g2([int(t) for t in a.ef.split(",") if t.strip()], blender=not a.no_blender)
    if a.gate == "g3":
        return g3([int(t) for t in a.ef.split(",") if t.strip()], blender=not a.no_blender)
    if a.gate == "g5":
        muts = None if a.mutations is None else [int(t) for t in a.mutations.split(",") if t.strip()]
        if a.out:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import gate_props as GP
            GP.G5_OUT = Path(a.out)
        return g5([int(t) for t in a.ef.split(",") if t.strip()], recapture=a.recapture, mutations=muts,
                  props=not a.no_props, blender=not a.no_blender)
    if a.gate == "g5look":
        return g5look([int(t) for t in a.ef.split(",") if t.strip()], casts=a.casts, out=a.out, nolook=a.nolook)
    return 2


if __name__ == "__main__":
    sys.exit(main())
