"""THE BLENDER SURFACE ROUND TRIP (studies/walkmesh-attrs, offline, headless Blender): a real fork imported into the
add-on, faces marked with the Surfaces panel's operator, exported, built by the kit -- do the marks reach the built
.bgi, exactly, and does nothing else move?

  1. `ff9mapkit import <field> --editable` (default Dali 350: a plain floor, a door strip floor 0xA001, an alternate
     footstep floor 0x1001). That toml ships `[walkmesh] bgi` -- the add-on's VERBATIM case -- so lane A switches it
     to `obj = "walkmesh.obj"` + links + frame = "world", as the toml's own comment says to reshape.
  2. Blender (blender_surfaces_bl.py), from THIS checkout's add-on:
       B plain    -- Import Field + Export Field, no marks
       C marked   -- marks through the operator in Object Mode and Edit Mode, Preview on, CLEAR on a door strip,
                     Export from Edit Mode
       V verbatim -- the same marks on the untouched `bgi =` toml: Export must warn and leave the walkmesh alone
       novel      -- a from-scratch quad: unmarked = the old OBJ byte for byte; a mark tags both triangles
  3. The kit: each lane's walkmesh through build.resolve_walkmesh (what the build ships), and with --full-build the
     real `ff9mapkit build` too (needs extracted templates -- a fresh worktree has none: pass --build-kit
     C:\\gd\\Dream-World-IX\\ff9mapkit, whose kit this branch does not change, or run extract-templates).

PASS = B builds byte-identical to A (every imported face tagged with its own donor value == the kit's carry), C's
triangles are exactly the marks (a CLEARed face takes the carry back), C differs from A in triFlags only, V's
walkmesh is untouched and the export warned, and every in-Blender check held.

Pre-existing, NOT this round: a Blender re-export of an `--editable` fork writes the import's UNNAMED gateways into
the scene.toml as spatial-only rows, and `_merge_entities` appends them beside the field.toml's (no `to`), so the
project no longer validates. The runner strips those rows from B/C's scene.toml and says so.

Run from <checkout>/ff9mapkit:  py ../studies/walkmesh-attrs/blender_surfaces.py [--full-build] [--build-kit DIR]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.getcwd())
import ff9mapkit as _pkg
CHECKOUT = Path(__file__).resolve().parents[2]
_HERE = CHECKOUT / "ff9mapkit" / "ff9mapkit"
assert Path(_pkg.__file__).resolve().parent == _HERE, (_pkg.__file__, _HERE)   # run from <checkout>/ff9mapkit
from ff9mapkit import build as BLD
from ff9mapkit.scene import bgi as B

ADDON_PARENT = CHECKOUT / "ff9mapkit" / "blender"
BL_SCRIPT = Path(__file__).resolve().parent / "blender_surfaces_bl.py"
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"


def run(cmd, cwd=None, log=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if log is not None:
        Path(log).write_text(r.stdout + r.stderr, encoding="utf-8")
    return r


def switch_to_obj(toml: Path):
    s = toml.read_text(encoding="utf-8")
    m = re.search(r'(?m)^bgi = "walkmesh\.bgi".*$', s)
    assert m, f"{toml}: no `bgi = \"walkmesh.bgi\"` line to switch"
    links = 'links = "walkmesh.links.toml"\n' if (toml.parent / "walkmesh.links.toml").is_file() else ""
    toml.write_text(s.replace(m.group(0), f'obj = "walkmesh.obj"\n{links}frame = "world"', 1), encoding="utf-8",
                    newline="\n")


def strip_unnamed_scene_gateways(scene: Path) -> int:
    s = scene.read_text(encoding="utf-8")
    s2, n = re.subn(r'(?m)^\[\[gateway\]\]\nzone = .*\n\n?', "", s)
    scene.write_text(s2, encoding="utf-8", newline="\n")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--field", default="350")
    ap.add_argument("--blender", default=DEFAULT_BLENDER)
    ap.add_argument("--work", default=None, help="work folder (default: a fresh temp dir)")
    ap.add_argument("--full-build", action="store_true", help="also run the real `ff9mapkit build` per lane")
    ap.add_argument("--build-kit", default=str(CHECKOUT / "ff9mapkit"),
                    help="the <checkout>/ff9mapkit whose `ff9mapkit build` --full-build runs (needs templates)")
    args = ap.parse_args()
    work = Path(args.work or tempfile.mkdtemp(prefix="blsurf_"))
    work.mkdir(parents=True, exist_ok=True)
    out = {"field": args.field, "lanes": {}, "checks": {}, "notes": []}   # no local paths: the JSON is committed
    kit = CHECKOUT / "ff9mapkit"

    donor = work / "donor"
    if not donor.is_dir():
        r = run([sys.executable, "-m", "ff9mapkit", "import", args.field, "--editable", "--out", str(donor)], cwd=kit,
                log=work / "import.log")
        assert r.returncode == 0, f"import failed: see {work / 'import.log'}"
    [toml_name] = [p.name for p in donor.glob("*.field.toml")]
    for lane in "ABCV":
        shutil.rmtree(work / lane, ignore_errors=True)
    shutil.copytree(donor, work / "A")
    switch_to_obj(work / "A" / toml_name)
    shutil.copytree(work / "A", work / "B")
    shutil.copytree(work / "A", work / "C")
    shutil.copytree(donor, work / "V")

    for mode, lane in (("plain", "B"), ("marked", "C"), ("verbatim", "V"), ("novel", None)):
        res_json = work / f"bl_{mode}.json"
        r = run([args.blender, "--background", "--factory-startup", "--python", str(BL_SCRIPT), "--",
                 str(ADDON_PARENT), mode, str(work / lane) if lane else "-", str(res_json)], log=work / f"bl_{mode}.log")
        assert res_json.is_file(), f"Blender {mode} produced no result: see {work / f'bl_{mode}.log'}"
        res = json.loads(res_json.read_text())
        res["stdout_warnings"] = [ln for ln in r.stdout.splitlines() if ln.startswith("Warning:")]
        out["lanes"][mode] = {k: v for k, v in res.items() if k not in ("expected",)}
        for k, v in res["checks"].items():
            out["checks"][f"blender.{mode}.{k}"] = v
        if mode == "marked":
            expected = res["expected"]
        if mode == "verbatim":
            out["checks"]["blender.verbatim.export_warned"] = any("NOT in the build" in w for w in res["stdout_warnings"])
            out["checks"]["blender.verbatim.walkmesh_obj_untouched"] = not res["walkmesh_obj_rewritten"]

    scene_name = toml_name.replace(".field.toml", ".scene.toml")
    for lane in "BC":
        n = strip_unnamed_scene_gateways(work / lane / scene_name)
        out["notes"].append(f"{lane}: stripped {n} unnamed spatial-only [[gateway]] row(s) from the Blender scene.toml "
                            f"(pre-existing merge bug, see the docstring)")

    built = {}
    for lane in "ABC":
        w: list = []
        built[lane] = BLD.resolve_walkmesh(BLD.FieldProject.load(work / lane / toml_name), None, w)
        out["lanes"].setdefault(f"kit_{lane}", {})["warnings"] = [x for x in w if "walkmesh" in x or "surface" in x]
        if args.full_build:
            dst = work / f"out_{lane}"
            shutil.rmtree(dst, ignore_errors=True)
            r = run([sys.executable, "-m", "ff9mapkit", "build", str(work / lane / toml_name), "--out", str(dst)],
                    cwd=args.build_kit, log=work / f"build_{lane}.log")
            hits = glob.glob(str(dst / "StreamingAssets" / "**" / "*.bgi.bytes"), recursive=True)
            out["checks"][f"full_build.{lane}.ok"] = r.returncode == 0 and len(hits) == 1
            if r.returncode == 0 and len(hits) == 1:
                out["checks"][f"full_build.{lane}.bgi_equals_resolve_walkmesh"] = Path(hits[0]).read_bytes() == built[lane]

    ma, mb, mc = (B.BgiWalkmesh.from_bytes(built[x]) for x in "ABC")
    dn = B.BgiWalkmesh.from_file(donor / "walkmesh.bgi")
    out["checks"]["A_is_the_carry"] = [t.tri_flags for t in ma.tris] == [(t.tri_flags & 0xFF00) | 1 for t in dn.tris]
    out["checks"]["B_equals_A_byte_for_byte"] = built["B"] == built["A"]
    want = [e if e else ta.tri_flags for e, ta in zip(expected, ma.tris)]
    out["checks"]["C_triangles_are_the_marks"] = len(mc.tris) == len(want) and [t.tri_flags for t in mc.tris] == want

    def no_flags(data):
        m = B.BgiWalkmesh.from_bytes(data)
        for t in m.tris:
            t.tri_flags = 0
        return m.to_bytes()
    out["checks"]["C_differs_from_A_in_triFlags_only"] = no_flags(built["C"]) == no_flags(built["A"])
    out["changed_triangles"] = [[i, f"{a.tri_flags:#06x}", f"{c.tri_flags:#06x}"]
                                for i, (a, c) in enumerate(zip(ma.tris, mc.tris)) if a.tri_flags != c.tri_flags]
    out["checks"]["V_walkmesh_bgi_untouched"] = (work / "V" / "walkmesh.bgi").read_bytes() == (donor / "walkmesh.bgi").read_bytes()
    out["pass"] = all(v is True for v in out["checks"].values())
    dest = Path(__file__).with_suffix(".json")
    dest.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out["checks"].items():
        print(f"{'ok ' if v is True else 'BAD'} {k}")
    print(f"{len(out['changed_triangles'])} triangle(s) changed vs the carry; PASS = {out['pass']}  -> {dest}")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
