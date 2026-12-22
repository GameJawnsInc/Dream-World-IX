#!/usr/bin/env python3
"""One room's final picture, from its scene to the field that is ready to deploy: every render, the finish, and all that has to be
done again after a finish, in the order it has to be done.

    py studies/aerie-campaign/artpass/final.py --room lift                    # everything
    py studies/aerie-campaign/artpass/final.py --room lift --only finish      # the renders are there: from the finish on
    py studies/aerie-campaign/artpass/final.py --room lift --only render      # the renders alone
    py studies/aerie-campaign/artpass/final.py --list                         # the table
    ... --spp 64      samples (the renders are denoised; 64 and 160 cannot be told apart in the finished picture)
    ... --turn FILE   run each render through this program first (a queue for the one graphics card)

A room's renders, its finish options and what follows are one row of ``ROOMS``: this file is where they are kept (the README's
finish lines are those of the passes before the seventh). ``twin`` renders are the same room with one thing changed (no flags,
the doors half open, no mirror): each is graded with the very curves the room's own finish settled on (look.py ``--like``) and kept
as out/<key>/plate_<tag>.png, so it differs from the plate in that one thing and nowhere else."""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ZONE = HERE.parent
ART, RUN = HERE / "art.py", ZONE / "blockout" / "run.py"

BELLS = "--exposure 1.1 --haze 0 --vignette 0 --warm 0.0 --warm-gain 1.2 --green-gain 0.95"
SPUR = "--exposure 1.1 --haze 0 --vignette 0 --warm 0.035 --warm-gain 1.45 --green-gain 0.95"
ROOMS = {
    "lift": dict(lamps=True, finish=BELLS + " --split 0.25 --sea -3450,460,1300,0.38,650 --glow-gain 0.9"),
    "cloister": dict(finish=BELLS + " --split 0.25 --sea -2750,460,1300,0.36,700"),
    "rainhall": dict(lamps=True, shaft=True, finish=BELLS + " --split 0.0 --bloom 0.3 --value-pos 0.5,0.1,0.3,0.35,0.35,0.4,0.6 --glow-gain 1.1"),
    "bellloft": dict(lamps=True, finish=BELLS + " --split 0.0 --sea -7900,900,4200,0.45,900 --value-pos 0.5,0.5,0.5,0.5,0.5,0.2,0.4 --glow-gain 0.9"),
    "flagstair": dict(lamps=True, finish=BELLS + " --split 0.2 --sea -900,180,600,0.38,320 --glow-gain 0.9"),
    "ledge": dict(finish=BELLS + " --split 0.25 --sea -820,260,620,0.38,400"),
    "shrine": dict(lamps=True, twins={"noflags": "--lamps 0 --flags 0"}, flags="noflags", finish=BELLS + " --split 0.25 --sea -1000,300,800,0.36,420,0,0.3 --glow-gain 0.9"),
    "windpipe": dict(shaft=True, finish="--exposure 1.1 --haze 0 --vignette 0 --warm 0.0 --warm-gain 1.0 --green-gain 1.0 --split 0.0 --bloom 0.4 --value-pos 0.3,0.3,0.4,0.5,0.55,0.6,0.7"),
    "roost": dict(finish=BELLS + " --split 0.25 --sea -3150,420,2600,0.4,500,0,0,9000/-1900,260,800,0.3,380,0,0,0,9000"),
    "watch": dict(finish=BELLS + " --split 0.25 --sea -1000,300,900,0.36,420,0,0.6"),
    "gate": dict(twins={"noflags": "--flags 0", "leaf0": "--swing 0", "leaf175": "--swing 17.5", "leaf35": "--swing 35", "leaf525": "--swing 52.5"},
                 flags="noflags", leaves=True, finish=SPUR + " --split 0.0 --sea -3350,460,1500,0.34,700"),
    "yard": dict(lamps=True, twins={"noflags": "--lamps 0 --flags 0"}, flags="noflags", finish=SPUR + " --split 0.0 --sea -3350,460,1500,0.34,700"),
    "cabin": dict(lamps=True, shaft=True, finish="--exposure 1.1 --haze 0 --vignette 0.2 --warm 0.0 --warm-gain 1.0 --green-gain 1.0 --sat-bias 0 --split 0.0 --glow-gain 1.5"),
    "tower": dict(twins={"nomirror": "--mirror 0"}, shaft=True, tower=True, finish=SPUR + " --split 0.0 --sea -5200,700,5200,0.34,900 --value-pos 0.5,0.85,0.9,0.5,0.5,0.5,0.5"),
}


def run(cmd, log=None, grep=None, may_fail=False):
    t = time.time()
    p = subprocess.run([sys.executable, *[str(c) for c in cmd]], cwd=ROOT, text=True, capture_output=True, encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    if log:
        Path(log).write_text(out, encoding="utf-8")
    name = " ".join(Path(str(c)).name if os.sep in str(c) else str(c) for c in cmd)
    print(f"[{time.strftime('%H:%M:%S')}] {'ok ' if p.returncode == 0 else 'EXIT %d ' % p.returncode}{name[:150]}  ({time.time() - t:.0f} s)", flush=True)
    for line in out.splitlines():
        if grep and any(g in line for g in grep):
            print("    " + line.strip()[:190], flush=True)
    if p.returncode != 0 and not may_fail:
        print("\n".join(out.splitlines()[-25:]))
        raise SystemExit(f"stopped at: {name}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--room", choices=sorted(ROOMS))
    ap.add_argument("--only", choices=("render", "finish"))
    ap.add_argument("--spp", default="64")
    ap.add_argument("--turn")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--scene", default="", help="more options for every one of the room's renders (\"--cloud 0\")")
    a = ap.parse_args()
    if a.list or not a.room:
        for k, r in ROOMS.items():
            print(f"{k:10s} renders: art{', unlit' if r.get('lamps') else ''}{''.join(', ' + t for t in r.get('twins', {}))}\n           finish: --look 2 {r['finish']}")
        return
    k, r = a.room, ROOMS[a.room]
    out, art = ZONE / "out" / k, ZONE / f"HG_{k.upper()}" / "art"
    jobs = [("art", "")] + ([("unlit", "--lamps 0")] if r.get("lamps") else []) + list(r.get("twins", {}).items())
    if a.only != "finish":
        for tag, more in jobs:
            head = [a.turn, sys.executable] if a.turn else []
            run([*head, ART, "render", "--room", k, "--tag", tag, "--spp", a.spp, "--", *more.split(), *a.scene.split()], grep=("rendered",))
        if a.only == "render":
            return
    opts = r["finish"].split()
    plain = [o for i, o in enumerate(opts) if o != "--glow-gain" and (i == 0 or opts[i - 1] != "--glow-gain")]
    run([ART, "finish", "--room", k, "--look", "2", *(["--unlit", "unlit"] if r.get("lamps") else []), *opts], log=out / "finish.log", grep=("light layers", "front layers"))
    for tag in r.get("twins", {}):
        run([ART, "finish", "--room", k, "--tag", tag, "--look", "2", "--flat", "1", "--like", "art", *plain])
        shutil.copyfile(out / f"flat_{tag}.png", out / f"plate_{tag}.png")
    if r.get("shaft"):
        run([ART, "shaft", "--room", k], grep=("shaft ",))
    if r.get("tower"):
        shutil.copyfile(out / "plate_nomirror.png", art / "plate_nomirror.png")
        run([HERE / "tower_pennant.py"])
        run([HERE / "flags.py", "--room", k])
    elif r.get("flags"):
        run([HERE / "flags.py", "--room", k, "--bare", out / f"plate_{r['flags']}.png"], grep=("position",))
    run([RUN, "--room", k, "--only", "rewire,build,lint,probe"], log=out / "final_build.log", grep=("WARN", "ERROR", "error:"))
    if r.get("leaves"):                                       # (it reads the slices' depths from the scene.toml that rewire has just written)
        run([HERE / "gate_leaves.py"], grep=("differs", "position", "z ="))
        run([RUN, "--room", k, "--only", "build,lint"], grep=("WARN", "ERROR", "error:"))
    run([ART, "seams", "--room", k], grep=("show no surface",), may_fail=True)
    run([ART, "occlusion", "--room", k, "--tag", "art", "--inset", "80"], grep=("spot",), may_fail=True)
    run([ART, "check", "--room", k], log=out / "check.log", grep=("<-",), may_fail=True)


if __name__ == "__main__":
    main()
