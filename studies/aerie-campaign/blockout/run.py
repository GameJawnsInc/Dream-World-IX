#!/usr/bin/env python3
"""Make one Highgale Heights room's blockout end to end, or any part of it.

    py studies/aerie-campaign/blockout/run.py --room lift               # everything
    py studies/aerie-campaign/blockout/run.py --room lift --only wire,build,probe
    py studies/aerie-campaign/blockout/run.py --all --only wire          # every room's plan

Black Lantern Village's run.py, with every tool run through hm.py (which hands the shared tools THIS campaign's
rooms.py) and the Blender scenes taken from our scenes/.

Steps, in order:
    wire     plan -> walkmesh.obj, scene.toml, out/<key>/plan.npz + plan.png   (wire.py)
    cams     the field camera -> out/<key>/cam.json                             (cams.py)
    render   Blender builds scenes/<key>.py and renders it (--spp, default 32)  (bl_block.Stage)
    finish   render -> art/plate.png + front pieces                             (finish.py)
    rewire   wire again, now with the layers, and draw out/<key>/overlay.png
    build    ff9mapkit build into out/<key>/dist (proves the field compiles)
    lint     ff9mapkit lint
    probe    tools/field_layout_probe.py -> out/<key>/probe/{topdown,camview}.png + report.txt

Blender: $BLENDER, else ``blender`` on the PATH (a Linux cloud lane: tools/cloud_artpass_setup.sh), else
C:/Program Files/Blender Foundation/Blender 5.1/blender.exe. Every step but build runs without the game install
(the README's *Splitting an art pass*).
"""
import argparse
import os
import shutil
import subprocess
import time
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(HERE))
import hm  # noqa: E402
RM = hm.use_our_rooms()

STEPS = ["wire", "cams", "render", "finish", "rewire", "build", "lint", "probe"]
BLENDER = (os.environ.get("BLENDER") or shutil.which("blender")
           or r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def sh(cmd, cwd=None):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, text=True, capture_output=True)
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out


def tail(text, n=25):
    lines = [l for l in text.splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def run(room, steps, spp, res):
    py = sys.executable
    ok = True
    for step in steps:
        if step in ("wire", "rewire"):
            rc, out = sh([py, HERE / "hm.py", "wire", "--room", room.key])
            print(out.rstrip())
        elif step == "cams":
            rc, out = sh([py, HERE / "hm.py", "cams", "--room", room.key])
            print(out.rstrip())
        elif step == "render":
            # Blender exits 0 when the -P script raises, so the exit code alone let a crashed scene through to finish,
            # which then cut the PREVIOUS render (the Offering Shrine's run): fail unless this run wrote a fresh render
            t0 = time.time()
            rc, out = sh([BLENDER, "-b", "--factory-startup", "-P", room.scene_py, "--", "--spp", spp, "--res", res])
            npz = room.out / "render_blockout.npz"
            if rc == 0 and ("Traceback (most recent call last)" in out or not npz.is_file() or npz.stat().st_mtime < t0):
                print(f"!! {room.key}: Blender exited 0 but the scene did not write a fresh {npz.name} "
                      f"(see out/{room.key}/blender.log)")
                rc = 1
            keep = [l for l in out.splitlines() if any(k in l for k in ("CAMERA CHECK", "scene:", "wrote", "Error", "Traceback",
                                                                        "error", "File \"", "raise", "GPU",
                                                                        "render device"))]
            print("\n".join(keep[-30:]))
            (room.out / "blender.log").write_text(out, encoding="utf-8")
        elif step == "finish":
            rc, out = sh([py, HERE / "hm.py", "finish", "--room", room.key])
            print(out.rstrip())
        elif step == "build":
            rc, out = sh([py, "-m", "ff9mapkit", "build", room.toml, "--out", room.out / "dist"], cwd=KIT)
            print(tail(out))
        elif step == "lint":
            rc, out = sh([py, "-m", "ff9mapkit", "lint", room.toml], cwd=KIT)
            print(tail(out, 40))
            if rc and " 0 error(s)" in out:
                rc = 0               # warnings only: a flag another room sets reads as "never set" here
        elif step == "probe":
            rc, out = sh([py, ROOT / "tools" / "field_layout_probe.py", room.toml, "--out", room.out / "probe"], cwd=ROOT)
            print(tail(out, 40))
        else:
            raise SystemExit(f"unknown step {step}")
        if rc != 0:
            print(f"!! {room.key}: step {step} FAILED (exit {rc})")
            ok = False
            if step in ("wire", "cams", "render", "finish"):
                break
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--room")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default=",".join(STEPS))
    ap.add_argument("--spp", default="32")
    ap.add_argument("--res", default="100")
    a = ap.parse_args()
    steps = [s for s in a.only.split(",") if s]
    keys = RM.ORDER if a.all else [a.room]
    results = {k: run(RM.Room(k), steps, a.spp, a.res) for k in keys}
    print("\n".join(f"{k}: {'OK' if v else 'FAILED'}" for k, v in results.items()))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
