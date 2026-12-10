"""HG_WATCH (31709) -- the Watch Steps, the ART PASS: THE SKELETON. Only the gorge it shares with the Offering Shrine.

    py studies/aerie-campaign/artpass/art.py dry    --room watch --scale 4 --npz       (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room watch --walk 14             (what the game shows from where)

WRITTEN BY THE OFFERING SHRINE'S PASS, to prove from this room's camera that the gorge the Shrine draws is the gorge
this room stands on (artpass/gorge.py; README, *The Offering Shrine*, the part for this room's pass). It has NOT been
rendered, finished, wired or deployed, and this room's art pass starts from it.

What it draws: everything in gorge.py, moved into this room's frame by ``gorge.SHIFT``, which is the plan's
SHRINE_SHIFT LESS ``gorge.WIDER`` (350 east, 1,500 north): the owner had the gorge drawn over two persons wide (the
plans' gap could be jumped), and it was widened by drawing the far side further off in the Shrine's picture. Neither
plan moved. So in THIS room's frame its own side is exactly where its plan has it, and the Shrine's side is 350
further west and 1,500 nearer the camera than the plan's backdrop says:
  - THE SHRINE'S BRIDGEHEAD IS NOT ON THIS ROOM'S CANVAS ANY MORE (the prow's east end lands at column -100, the posts
    at -124 and -129, the stub's end at -88, the pulley at -91, the hanging deck's foot at column -21, row 476). The
    brief's item 8 (the cut bridge seen from this side, the Shrine's posts across the gap) cannot be had: what this
    room has of the bridge is its own post with the ropes cut and hanging, the sill, and the two cables running from
    the roller down to the left and off the canvas's left edge
  - what it does see across the gulf, upper left: the gorge's west wall (the massif that stands north of the Shrine)
  - this side (this room's foreground), at the detail the Shrine's pass could give it: the gorge's east wall under the
    rim and round the winch ledge, the rim's face over the ledge, the bank and the high wall behind the path; the far
    anchor post (front piece 10) with its axe notches on the east side and its two ropes cut square and hanging down
    the gorge face, the sill stone; the capstan winch, the roller, the two tarred cables, the basket on them (column
    63, row 361), tonight's sacks, jar and coil
  - ``G.far_east()``: this room's own east part, PLAIN: the rim's front lip and the top landing's, the top landing's
    west wall and floor, the two flights as plain cut steps. The Shrine never sees it: redraw it freely
  - the Mist: wide and open at the lower left, where the gorge now is
The dry run of 2026-12-10: the far post's foot at this room's (-470, -1000, 350), the winch at (-400, -1275): the
plan's POST and WINCH to the unit; 32 pixels of the skeleton show nothing (canvas 192 to 200 by 0 to 16, above the
game's window, and one at 272 to 280 by 152 to 160): this room's pass closes them.

WHAT IS LEFT FOR THIS ROOM'S PASS (brief/watch.md): the steps' treads, kerbs and whitewashed nosings (items 2, 6); the
windbreak, the sentry's things, the signal mirror (front piece 11), the whitewashed kerb stones, the thistles (items
4, 5, 6, 7); the rim's lichen and wear (item 9); the whitewash on the lip and on the winch flight; the big sunlit cliff
at the bottom right under a cloud's shadow; the grade, the lights, the walk. And its own audit: the winch's bars stand
5 south of the plan's cut round the winch.

WHAT THIS ROOM MUST NOT CHANGE WITHOUT RE-RENDERING THE SHRINE: gorge.py's ``WIDER``, its lines and heights,
``near_rock``, ``far_rock``, ``near_bridge``, ``far_bridge``, ``rigging``, ``mist`` and ``SUN_LIFT``, and the kit's
gorge builders (add keywords that default to what is there; add methods). ``far_east`` is this room's own.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()
import bl_block as BB  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import gorge as GG  # noqa: E402

A, B = K.A, K.B

ARGS = {"mist": 0.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("watch")
PLN = S.room.plan()
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
MIST_VALUE = ARGS["mist"] or GG.MIST_VALUE
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


G = GG.Gorge(mb, view="watch", pieces={"far_post": PIECE["anchor"]})

_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def where(name, p):
    """Print where a point of THE SHRINE'S frame lands in this room's frame and on its canvas."""
    q = G.to_scene(np.asarray(p, float))
    rel = np.array([q[0] - _POS[0], q[2] - _POS[1], q[1] - _POS[2]])
    t = rel @ _FW
    c = S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t
    r = S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t
    print(f"AT {name}: this room's ({q[0]:.0f}, {q[1]:.0f}, {q[2]:.0f}) -> column {c:.0f}, row {r:.0f}")


def main():
    G.near_rock()
    G.far_rock()
    G.far_east()
    G.near_bridge()
    G.far_bridge()
    G.rigging()
    G.mist(value=MIST_VALUE)
    P = G.parts
    where("the Shrine's south post (its foot)", (GG.POSTS[0][0], GG.POSTS[0][1], GG.HS))
    where("the Shrine's north post (its head)", P["posts"][1]["head"])
    where("the prow's east end (the stub's root)", (GG.PE, GG.PMID[1], GG.HS))
    where("the stub's end", P["stub"]["at"](P["stub"]["length"], 0.0, 0.0))
    where("the hanging deck's foot", P["deck_ends"][0])
    where("the pulley's hub", P["pulley"]["hub"])
    where("the roller (the cables' lip)", P["roller"][0])
    where("the winch (the drum's middle, its axle)", (GG.WINCH[0], GG.WINCH[1], GG.H_LEDGE + 150.0))
    where("the winch's head", P["winch"]["hub"])
    where("the basket's spreader", P["basket"]["spreader"][0])
    where("the far post's foot", (GG.FAR_POST[0], GG.FAR_POST[1], GG.H_RIM))
    where("the far post's head", P["far_post"]["head"])
    where("the sill stone", (GG.SILL[0], GG.SILL[1], GG.H_RIM))
    print("THIS ROOM'S PLAN: the far post at", PLN.POST, "the winch at", PLN.WINCH, "the rim", PLN.H_RIM, "the ledge", PLN.H_LEDGE)
    MATS = GG.materials(K.materials(), MIST_VALUE)
    K.build(MBS, MATS)
    K.sunlight(S, lift=GG.SUN_LIFT)
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.render()


main()
