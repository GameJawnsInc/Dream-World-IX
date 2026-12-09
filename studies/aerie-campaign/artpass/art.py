#!/usr/bin/env python3
"""Run Black Lantern Village's art-pass tools on THIS campaign's rooms.

    py studies/aerie-campaign/artpass/art.py occlusion --room cloister --tag blockout --inset 80
    py studies/aerie-campaign/artpass/art.py render    --room cloister [--tag art] [--spp 160] [-- any option the scene reads]
    py studies/aerie-campaign/artpass/art.py finish    --room cloister [--tag art] [any option of the village finish]
    py studies/aerie-campaign/artpass/art.py check     --room cloister [--tag art]

The tools are ../../village-cave-campaign/artpass/ (finish.py, occlusion.py; slices.py and lib.py as libraries), unchanged.
They know a campaign only through ``import rooms``; this loads OUR rooms.py as that module first (blockout/hm.py), so
every path they read or write is this campaign's: out/<key>/, the HG_* member folders, plans/.

    occlusion   the occlusion audit on a render's own depth and index passes -> out/<key>/occlusion_<tag>.png
    render      Blender builds artpass/<key>.py (this folder) and renders it -> out/<key>/render_<tag>.npz ...
                Fails when the scene did not write a fresh render (Blender exits 0 when the script raises).
    finish      the paint-over and the cut -> HG_<NAME>/art/plate.png + front pieces, out/<key>/flat_<tag>.png
    check       the picture against the room's paint brief (studies/field-painting/check.py)

After ``finish``: ``py studies/aerie-campaign/blockout/run.py --room <key> --only rewire,build,lint,probe`` places the new
layers and proves the field builds, exactly as for a blockout.

A scene of this campaign (artpass/<key>.py) starts:

    import sys
    from pathlib import Path
    HERE = Path(__file__).resolve().parent
    sys.path.insert(0, str(HERE.parent / "blockout"))
    import hm
    RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
    import bl_block as BB              # the Stage
    sys.path.insert(0, str(HERE))
    import kit as K                    # THIS campaign's builders (kit.py here; never name it lib.py: the village's is ``lib``)
    A = K.A                            # the village's art-pass library (kit.py loads it), B = A.load_vivi("bl_lib")
"""
import os
import runpy
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VILLAGE_ART = HERE.parents[1] / "village-cave-campaign" / "artpass"
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

TOOLS = ("occlusion", "finish")
BLENDER = (os.environ.get("BLENDER") or shutil.which("blender")
           or r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def render(argv):
    RM = hm.use_our_rooms()
    key = opt(argv, "--room")
    if key not in RM.ROOMS:
        raise SystemExit(f"render: --room must be one of {', '.join(RM.ORDER)}")
    room = RM.Room(key)
    scene = HERE / f"{key}.py"
    if not scene.is_file():
        raise SystemExit(f"render: no scene {scene}")
    tag = opt(argv, "--tag", "art")
    rest = [a for i, a in enumerate(argv) if a not in ("--room", "--tag", "--") and (i == 0 or argv[i - 1] not in ("--room", "--tag"))]
    if "--spp" not in rest:
        rest += ["--spp", "160"]
    if "--save_blend" not in rest:
        rest += ["--save_blend", "0"]
    cmd = [BLENDER, "-b", "--factory-startup", "-P", str(scene), "--", "--tag", tag, *rest]
    print("$", " ".join(cmd), flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, text=True, capture_output=True)
    out = (p.stdout or "") + (p.stderr or "")
    room.out.mkdir(parents=True, exist_ok=True)
    (room.out / f"blender_{tag}.log").write_text(out, encoding="utf-8")
    npz = room.out / f"render_{tag}.npz"
    fresh = npz.is_file() and npz.stat().st_mtime >= t0
    if p.returncode != 0 or "Traceback (most recent call last)" in out or not fresh:
        tail = "\n".join([l for l in out.splitlines() if l.strip()][-30:])
        print(tail)
        raise SystemExit(f"!! {key}: the scene did not write a fresh {npz.name} (Blender exit {p.returncode}); "
                         f"see out/{key}/blender_{tag}.log")
    print(f"rendered {npz}  ({time.time() - t0:.0f} s)")


def check(argv):
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    tag = opt(argv, "--tag", "art")
    cmd = [sys.executable, str(ROOT / "studies" / "field-painting" / "check.py"), str(room.out / f"flat_{tag}.png"),
           str(room.toml), "--brief", str(room.out / "paint_brief")]
    print("$", " ".join(cmd), flush=True)
    raise SystemExit(subprocess.run(cmd).returncode)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TOOLS + ("render", "check"):
        raise SystemExit(f"usage: art.py {{{'|'.join(TOOLS + ('render', 'check'))}}} --room <key> [options]")
    tool = sys.argv.pop(1)
    if tool == "render":
        render(sys.argv[1:])
    elif tool == "check":
        check(sys.argv[1:])
    else:
        hm.use_our_rooms()
        sys.argv[0] = str(VILLAGE_ART / f"{tool}.py")
        runpy.run_path(str(VILLAGE_ART / f"{tool}.py"), run_name="__main__")
