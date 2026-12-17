"""Rung C45's lab: a hull of your own (world-boat --model), in game.

    py studies/overworld-editor/c45_lab.py deploy              # world-boat --at 480,-1133 --name Kestrel --model 6321
    py tools/play.py studies/overworld-editor/c45_lab.py --label c45-hull

THE HULL is model 6321 (GEO_SUB_W0_KST): the Narciss minted to a new id (``model-mint GEO_SUB_W0_008``) and given a
mast, a yard and a billowed square sail in Blender (``c45/hull_sail.py``), brought back with ``model-import --id``.
New geometry on the Narciss's own skeleton, textured from its own wood and canvas.

THE ROUTE AND THE BOAT CHECKS are C44's lab, run whole on this hull (board, sail, land, the three ways it waits),
less its two rider checks: they count hair-yellow on the deck and below the screen's centre, calibrated on the Narciss
alone, and this hull's tan mast reads as hair (the party's hide is the anchor's object flag, not the hull's).

THE SAIL is counted aboard, in three stills: canvas-blue pixels (:func:`canvas_blue`) round the boat the camera follows.
CALIBRATED on C44's own stills of the Narciss at the same pose (``c44-rider-post``: aboard 629, after the poked reload
655, all of it the Narciss's two blue fins; sea, sky and shallows read 0), so :data:`SAIL_MIN` fails the stock hull.

THE FINS (both sides): a Blender round trip keeps ONE face of each two-sided pair (it cannot hold two faces on the
same three vertices; the engine culls back faces), and run ``c45-hull`` showed it: the Narciss's right fin vanished
(canvas-blue right of the hull, below the sail: 32 against the stock 335). ``model-import`` now puts the dropped faces
back (``gltf._restore_two_sided``); :func:`fins` measures it, CALIBRATED on both runs' stills: the stock Narciss aboard
reads 335 on the right (201 at the poked pose), the one-sided hull 1-33, so :data:`FIN_MIN` = 150.

THE ENGINE: a minted hull reaches ``ff9.w_movementMapConstructor``'s index-8 block, which finds the boat by the
Narciss's clone name (custom engine patch s51 adds the minted id). No exception through it, nor through the world
actor or the model factory, over the whole launch.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = Path(r"C:\gd\Dream-World-IX")

_spec = importlib.util.spec_from_file_location("c44_lab", HERE / "c44_lab.py")
C44 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C44)

HULL_ID = 6321
SAIL_MIN = 1100                   # canvas-blue pixels aboard: the Narciss reads 629-655 at this pose
FIN_MIN = 150                     # canvas-blue right of the hull below the sail: stock 335, one-sided hull 32
WORLD_PATHS = ("w_movementMapConstructor", "WMActor", "ModelFactory", "w_movement")


def _blue(r, g, b) -> bool:
    return b > 170 and b - r > 110 and b - g > 40


def fins(path) -> tuple:
    """Canvas-blue left and right of the screen's centre in the band below the sail where the fins stand aboard."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    px = im.load()
    w, h = im.size
    left = right = 0
    for y in range(h // 2 + 100, min(h, h // 2 + 200)):
        for x in range(w // 2 - 120, w // 2 + 120):
            if _blue(*px[x, y]):
                if x < w // 2:
                    left += 1
                else:
                    right += 1
    return left, right


def canvas_blue(path) -> int:
    """Canvas-blue pixels (the 321_3 sheet's cloth as the world lights it: b > 170, b-r > 110, b-g > 40) in the box
    round the screen's centre the camera keeps the boat in."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    px = im.load()
    w, h = im.size
    n = 0
    for y in range(max(0, h // 2 - 200), min(h, h // 2 + 260)):
        for x in range(max(0, w // 2 - 160), min(w, w // 2 + 160)):
            if _blue(*px[x, y]):
                n += 1
    return n


def aboard(g, rec):
    counts, sides = [], []
    for k in range(3):
        p = g.shot(f"c45-sail-{k}")
        counts.append(canvas_blue(p))
        sides.append(fins(p))
        g.wait_frames(8)
    rec["canvas_blue"], rec["fins"] = counts, sides
    g.check(min(counts) >= SAIL_MIN, f"aboard, the hull wears its sail (canvas-blue round the boat >= {SAIL_MIN} in "
            "every still; the Narciss reads 629-655 here)", json.dumps(counts))
    g.check(min(r for _l, r in sides) >= FIN_MIN, f"aboard, both fins show: the two-sided faces came through Blender "
            f"(canvas-blue right of the hull >= {FIN_MIN} in every still; stock 335, with them dropped 32)",
            json.dumps(sides))


def deploy() -> dict:
    B, _H = C44._kit()
    out = B.place(C44.BOAT_AT, mod_folder=C44.FOLDER, name=C44.NAME, model=HULL_ID,
                  backup_dir=MAIN / "backups" / "world-boat")
    print(json.dumps({k: out[k] for k in ("at", "name", "case", "stamp", "model", "rehulled", "written", "unchanged",
                                          "backups")}, indent=1, default=str))
    return out


def run(g):
    B, _H = C44._kit()
    out = {"t": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        b = B.deployed(C44.FOLDER)
        out["deployed"] = b
        g.check(bool(b) and b.get("model") == HULL_ID, f"the folder's boat wears hull {HULL_ID}", json.dumps(b))
        C44.RIDER = False
        C44.ABOARD_HOOK = aboard
        C44.run(g)
        ex = g.exceptions_since(None)
        ours = [str(e) for e in ex if e.through(*WORLD_PATHS)]
        out["exceptions"] = {"all": len(ex), "world": ours[:5]}
        g.check(not ours, "no exception through the world constructor, the world actor or the model factory over "
                "the whole launch", "; ".join(ours[:3]))
    finally:
        (g.run_dir / "c45_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["deploy"]:
        deploy()
    else:
        print(__doc__)
