#!/usr/bin/env python3
"""One room's final picture, from its scene to the field that is ready to deploy: every render, the finish, and all that has to be
done again after a finish, in the order it has to be done.

    py studies/aerie-campaign/artpass/final.py --room lift                    # everything
    py studies/aerie-campaign/artpass/final.py --room lift --only finish      # the renders are there: from the finish on
    py studies/aerie-campaign/artpass/final.py --room lift --only render      # the renders alone
    py studies/aerie-campaign/artpass/final.py --room watch --fix 1690,540,2010,760     # one small place of the scene was changed: only it is rendered
    py studies/aerie-campaign/artpass/final.py --list                         # the table
    ... --spp 64      samples (the renders are denoised; 64 and 160 cannot be told apart in the finished picture)
    ... --turn FILE   run each render through this program first (a queue for the one graphics card)

A room's renders, its finish options and what follows are one row of ``ROOMS``: this file is where they are kept (the README's
finish lines are those of the passes before the seventh). ``twin`` renders are the same room with one thing changed (no flags,
the doors half open, no mirror): only the window it differs in is rendered and laid over the room's own render, and it is graded with the
very curves the room's own finish settled on (look.py ``--like``) and kept as out/<key>/plate_<tag>.png, so it differs from the
plate in that one thing and nowhere else. A twin is (scene options, window in picture pixels: 4 to a game pixel)."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ZONE = HERE.parent
ART, RUN = HERE / "art.py", ZONE / "blockout" / "run.py"

BELLS = "--exposure 1.1 --haze 0 --vignette 0 --warm 0.0 --warm-gain 1.2 --green-gain 0.95"
SPUR = "--exposure 1.1 --haze 0 --vignette 0 --warm 0.035 --warm-gain 1.45 --green-gain 0.95"
ROOMS = {
    "lift": dict(lamps=True, finish=BELLS + " --split 0.25 --sea -3450,460,1300,0.38,650 --glow-gain 0.9"),
    "cloister": dict(finish=BELLS + " --split 0.25 --sea -2750,460,1300,0.36,700/-1500,420,2200,0.34,900,0,0,29200"),
    "rainhall": dict(lamps=True, shaft=True, finish=BELLS + " --split 0.0 --bloom 0.3 --sat-bias -9 --value-pos 0.5,0.1,0.3,0.35,0.35,0.4,0.6 --glow-gain 1.1"),
    "bellloft": dict(lamps=True, finish=BELLS + " --split 0.0 --sea -8250,900,4200,0.45,450 --sat-bias -6 --value-pos 0.3,0.3,0.35,0.45,0.45,0.3,0.5 --glow-gain 0.9"),
    "flagstair": dict(lamps=True, finish=BELLS + " --split 0.2 --sea -900,180,600,0.38,320 --glow-gain 0.9"),
    "ledge": dict(finish=BELLS + " --split 0.25 --sea -820,260,620,0.38,400/150,200,420,0.36,120,0,0,7250,9000,-700"),
    "shrine": dict(lamps=True, twins={"noflags": ("--lamps 0 --flags 0", (300, 720, 620, 960))}, flags="noflags", finish=BELLS + " --split 0.18 --sea -880,320,800,0.36,420,0,0.2 --glow-gain 0.9"),
    "windpipe": dict(shaft=True, finish="--exposure 1.1 --haze 0 --vignette 0 --warm 0.0 --warm-gain 1.0 --green-gain 1.0 --split 0.0 --bloom 0.4 --value-pos 0.3,0.3,0.45,0.55,0.6,0.65,0.8"),
    "roost": dict(finish=BELLS + " --split 0.08 --sea -3150,420,2600,0.4,500,0,0,9000/-1900,260,800,0.3,380,0,0,0,9000"),
    "watch": dict(finish=BELLS + " --split 0.2 --sea -880,320,900,0.36,420,0,0.25"),
    "gate": dict(twins={"noflags": ("--flags 0", (1280, 230, 1536, 470)), **{f"leaf{str(d).replace('.', '')}": (f"--swing {d}", (640, 280, 1120, 850)) for d in (0, 17.5, 35, 52.5)}},
                 flags="noflags", leaves=True, finish=SPUR + " --split 0.0 --sea -3350,460,1500,0.34,700"),
    "yard": dict(lamps=True, twins={"noflags": ("--lamps 0 --flags 0", (1460, 110, 2040, 350))}, flags="noflags", finish=SPUR + " --split 0.0 --sea -3350,460,1500,0.34,700"),
    "cabin": dict(lamps=True, shaft=True, finish="--exposure 1.1 --haze 0 --vignette 0.2 --warm 0.0 --warm-gain 1.0 --green-gain 1.0 --sat-bias -5 --split 0.0 --bloom 0.3 --glow-gain 1.5"),
    "tower": dict(twins={"nomirror": ("--mirror 0", (430, 830, 930, 1300)), "noflags": ("--cloths 0", (76, 880, 600, 1330))}, shaft=True, tower=True, finish=SPUR + " --split 0.0 --sea -5200,700,5200,0.34,900 --value-pos 0.5,0.85,0.9,0.5,0.5,0.5,0.5"),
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


def canvas(out):
    return [4 * v for v in json.loads((out / "cam.json").read_text(encoding="utf-8"))["range"]]


def window(out, win):
    """A twin's window as the scene's ``--window`` wants it: shares of the picture."""
    w, h = canvas(out)
    return "%.5f,%.5f,%.5f,%.5f" % (win[0] / w, win[1] / h, win[2] / w, win[3] / h)


def lay_over(out, tag, base, win):
    """The twin's window laid over the room's own render: out/<key>/render_<tag>.npz is a whole picture again."""
    w, h = canvas(out)
    with np.load(out / f"render_{base}.npz") as a, np.load(out / f"render_{tag}.npz") as b:
        H, W = a["depth"].shape
        x0, x1 = (int(round(v / w * W)) + d for v, d in ((win[0], 4), (win[2], -4)))      # (a few pixels in: the window's edge is not denoised as its middle is)
        y0, y1 = (int(round(v / h * H)) + d for v, d in ((win[1], 4), (win[3], -4)))
        x0, y0, x1, y1 = (0 if win[0] <= 0 else x0), (0 if win[1] <= 0 else y0), (W if win[2] >= w else x1), (H if win[3] >= h else y1)
        got = {}
        for k in ("rgb", "index", "depth"):
            got[k] = a[k].copy()
            got[k][y0:y1, x0:x1] = b[k][y0:y1, x0:x1]
    np.savez_compressed(out / f"render_{tag}.npz", **got)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--room", choices=sorted(ROOMS))
    ap.add_argument("--only", choices=("render", "finish"))
    ap.add_argument("--spp", default="64")
    ap.add_argument("--turn")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", action="store_true", help="print the room's renders as \"room tag spp scene options\", a line each, and stop")
    ap.add_argument("--scene", default="", help="more options for every one of the room's renders (\"--cloud 0\")")
    ap.add_argument("--fix", help="x0,y0,x1,y1 in picture pixels (4 to a game pixel): the scene was changed there and nowhere else, light and all. "
                    "Only that window is rendered and laid into the renders the room has; a twin whose own window meets it is rendered again")
    a = ap.parse_args()
    if a.list or not a.room:
        for k, r in ROOMS.items():
            print(f"{k:10s} renders: art{', unlit' if r.get('lamps') else ''}{''.join(', ' + t for t in r.get('twins', {}))}\n           finish: --look 2 {r['finish']}")
        return
    k, r = a.room, ROOMS[a.room]
    out, art = ZONE / "out" / k, ZONE / f"HG_{k.upper()}" / "art"
    jobs = [("art", "")] + ([("unlit", "--lamps 0")] if r.get("lamps") else []) + [(t, f"{o} --window {window(out, w)}") for t, (o, w) in r.get("twins", {}).items()]
    if a.jobs:
        print("\n".join(f"{k} {tag} {a.spp} {more}".strip() for tag, more in jobs))
        return
    if a.only != "finish":
        fix = tuple(int(v) for v in a.fix.split(",")) if a.fix else None
        for tag, more in jobs:
            head = [a.turn, sys.executable] if a.turn else []
            own = tag not in r.get("twins", {})
            if fix and not own:
                w = r["twins"][tag][1]
                if min(w[2], fix[2]) <= max(w[0], fix[0]) or min(w[3], fix[3]) <= max(w[1], fix[1]):
                    continue
            if fix and own:
                more = f"{more} --window {window(out, fix)}"
            run([*head, ART, "render", "--room", k, "--tag", "fix" if fix and own else tag, "--spp", a.spp, "--", *more.split(), *a.scene.split()], grep=("rendered",))
            if fix and own:
                lay_over(out, "fix", tag, fix)
                os.replace(out / "render_fix.npz", out / f"render_{tag}.npz")
        if a.only == "render":
            return
    opts = r["finish"].split()
    plain = [o for i, o in enumerate(opts) if o != "--glow-gain" and (i == 0 or opts[i - 1] != "--glow-gain")]
    run([ART, "finish", "--room", k, "--look", "2", *(["--unlit", "unlit"] if r.get("lamps") else []), *opts], log=out / "finish.log", grep=("light layers", "front layers"))
    for tag, (_o, win) in r.get("twins", {}).items():
        lay_over(out, tag, "unlit" if r.get("lamps") else "art", win)
        run([ART, "finish", "--room", k, "--tag", tag, "--look", "2", "--flat", "1", "--like", "art", *plain])
        shutil.copyfile(out / f"flat_{tag}.png", out / f"plate_{tag}.png")
    if r.get("shaft"):
        run([ART, "shaft", "--room", k], grep=("shaft ",))
    if r.get("tower"):
        shutil.copyfile(out / "plate_nomirror.png", art / "plate_nomirror.png")
        run([HERE / "tower_pennant.py", "--bare", out / "plate_noflags.png"])
        run([HERE / "flags.py", "--room", k, "--bare", out / "plate_noflags.png"])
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
