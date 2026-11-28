"""Rung 1 (studies/walkmesh-attrs/PLAN.md): deploy an `import --editable` fork of stock Dali 350 TWICE with its REBUILT
walkmesh (`[walkmesh] obj` + links) -- 30915 as the kit builds it now (the donor's triangle attributes carried) and 30916
with the carry switched OFF in this process (how every reshaped fork shipped before: every triangle 0x0001).

The import's art is the user's own install's bytes, so the fork lives OUTSIDE the repo (pass its directory); this script
only writes two lab tomls beside it and deploys them. The lab copies drop the fork's [[gateway]] rows (every Dali door
strip sits behind an exit zone, so a push into one would walk the player through the door first) and spawn the player
in front of the 19-triangle door strip at (-1575, 2942): its one open edge runs (-1301,2315)-(-1109,2471).

    py -m ff9mapkit import fbg_n06_vgdl_map099_dl_whl_0 --editable --out <dir> --id 30915 --name DALIW
    py ../studies/walkmesh-attrs/rung1_deploy.py <dir>          # from <checkout>/ff9mapkit
"""
from __future__ import annotations

import math
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__
from ff9mapkit import build as BLD  # noqa: E402

EDGE = (-1301, 2315, -1109, 2471)          # the strip's open edge (donor floor 1 tris -> floor 0 tri 66)
STANDOFF = 320                             # spawn distance from the edge, on the open side


def lab_tomls(fork: Path) -> dict:
    src = (fork / "DALIW.field.toml").read_text(encoding="utf-8")
    src = re.sub(r'(?m)^bgi = "walkmesh\.bgi".*$',
                 'obj = "walkmesh.obj"\nlinks = "walkmesh.links.toml"\nframe = "world"', src, count=1)
    assert 'obj = "walkmesh.obj"' in src, "the import's [walkmesh] bgi line moved"
    src = "".join(b for b in re.split(r"(?m)^(?=\[)", src) if not b.startswith("[[gateway]]"))
    ax, az, bx, bz = EDGE
    L = math.hypot(bx - ax, bz - az)
    nx, nz = (bz - az) / L, -(bx - ax) / L                    # the OPEN side's normal
    sx, sz = round((ax + bx) / 2 + STANDOFF * nx), round((az + bz) / 2 + STANDOFF * nz)
    src = re.sub(r"(?m)^spawn = \[.*\]$", f"spawn = [{sx}, {sz}]   # rung 1: in front of the door strip", src, count=1)
    out = {}
    for name, fid in (("DALIW", 30915), ("DALIO", 30916)):
        s = re.sub(r"(?m)^id = \d+$", f"id = {fid}", src, count=1)
        s = re.sub(r'(?m)^name = "DALIW"$', f'name = "{name}"', s, count=1)
        p = fork / f"lab_{name}.field.toml"
        p.write_text(s, encoding="utf-8", newline="\n")
        out[name] = p
    return out


def deploy(toml: Path, fid: int, name: str) -> None:
    sys.argv = ["deploy_field.py", str(toml), "--id", str(fid), "--name", name, "--text-block", str(fid)]
    try:
        runpy.run_path(str(ROOT / "tools" / "deploy_field.py"), run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            raise


if __name__ == "__main__":
    fork = Path(sys.argv[1]).resolve()
    labs = lab_tomls(fork)
    deploy(labs["DALIW"], 30915, "DALIW")
    real = BLD._carry_donor_tri_attributes
    BLD._carry_donor_tri_attributes = lambda *a, **k: None      # the pre-fix build, this process only
    try:
        deploy(labs["DALIO"], 30916, "DALIO")
    finally:
        BLD._carry_donor_tri_attributes = real
