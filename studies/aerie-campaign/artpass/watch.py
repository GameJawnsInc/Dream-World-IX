"""HG_WATCH (31709) -- the Watch Steps, the ART PASS: THE SKELETON. Only the gorge it shares with the Offering Shrine.

    py studies/aerie-campaign/artpass/art.py dry    --room watch --scale 4 --npz       (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room watch --walk 14             (what the game shows from where)

WRITTEN BY THE OFFERING SHRINE'S PASS, to prove from this room's camera that the gorge the Shrine draws is the gorge
this room stands on (artpass/gorge.py; README, *The Offering Shrine*, the part for this room's pass). It has NOT been
rendered, finished, wired or deployed, and this room's art pass starts from it.

What it draws: everything in gorge.py, moved into this room's frame by the plan's SHRINE_SHIFT:
  - across the gorge (this room's distance): the Shrine's prow, its two carved posts, the stub, the deck hanging into
    the gorge, the pulley under the stub, the saddle's east end, the massif behind it
  - this side (this room's foreground), at the detail the Shrine's pass could give it: the gorge's east wall under the
    rim and round the winch ledge, the rim's face over the ledge, the bank and the high wall behind the path; the far
    anchor post (front piece 10) with its axe notches on the east side and its two ropes cut square and hanging down
    the gorge face, the sill stone; the capstan winch, the roller, the two tarred cables to the Shrine's pulley, the
    basket on them, tonight's sacks, jar and coil
  - ``G.far_east()``: this room's own east part, PLAIN: the rim's front lip and the top landing's, the top landing's
    west wall and floor, the two flights as plain cut steps. The Shrine never sees it: redraw it freely
  - the Mist

WHAT IS LEFT FOR THIS ROOM'S PASS (brief/watch.md): the steps' treads, kerbs and whitewashed nosings (items 2, 6); the
windbreak, the sentry's things, the signal mirror (front piece 11), the whitewashed kerb stones, the thistles (items
4, 5, 6, 7); the rim's lichen and wear (item 9); the whitewash on the lip and on the winch flight; the big sunlit cliff
at the bottom right under a cloud's shadow; the grade, the lights, the walk. And its own audit: the winch's bars stand
5 south of the plan's cut round the winch.

WHAT THIS ROOM MUST NOT CHANGE WITHOUT RE-RENDERING THE SHRINE: gorge.py's ``near_rock``, ``far_rock``, ``near_bridge``,
``far_bridge``, ``rigging``, ``mist`` and ``SUN_LIFT`` (add keywords that default to what is there; add methods).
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
