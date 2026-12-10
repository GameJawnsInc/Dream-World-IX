"""HG_WATCH (31709) -- the Watch Steps, the ART PASS: THE SKELETON. Only the gorge it shares with the Offering Shrine.

    py studies/aerie-campaign/artpass/art.py dry    --room watch --scale 4 --npz       (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room watch --walk 14             (what the game shows from where)

WRITTEN BY THE OFFERING SHRINE'S PASS, to prove from this room's camera that the gorge the Shrine draws is the gorge
this room stands on (artpass/gorge.py; README, *The Offering Shrine*, the part for this room's pass). It has NOT been
rendered, finished, wired or deployed, and this room's art pass starts from it.

THIS ROOM HAS ITS OWN LAY OF THE GORGE (the owner, 2026-12-10: each room draws the other side deeper into its own
picture). ``os.environ["HG_GORGE_LAY"] = "watch"`` is set below BEFORE gorge.py is imported, and the module then lays
the Shrine's side 700 west and 1,800 north of the plans' narrow lay (``gorge.WIDER_WATCH``): north-WEST of this room's
post, across a gap of 1,153 (2.06 persons; ``gorge.gap()``), the bridge's line 2,335 long. This room's own side is
where its plan has it, to the unit. The Shrine's own picture is not touched by any of this (its dry run is the same
array before and after).

IT IS JUDGED ON THE WIDE CANVAS (768 by 448, the ``ext_wide`` preset: the same camera), which this room does not have
yet:

    py studies/aerie-campaign/artpass/art.py dry    --room watch --scale 2 --npz --range 768x448
    py studies/aerie-campaign/artpass/art.py window --room watch --range 768x448 --margin 25 --at "..."

What the dry run of 2026-12-10 showed on it (``where`` prints wide-canvas columns):
  - the Shrine's south post from (181, 167) to its head at (174, 120), the north post's head (179, 106), the stub's end
    (195, 165), the pulley (197, 191), the hanging deck's foot (219, 247); this room's post at columns 316 to 321, the
    winch (328, 285), the basket just off the lip (289, 292: ``rigging(basket_at=0.9)``)
  - the game's window: from the anchor event (columns 140 to 537, rows 96 to 319) and the ``bridge_end`` marker (131
    to 528, 88 to 311) the two posts stand whole, 34 to 50 columns inside the left edge, the north post's head 10 and
    18 rows under the frame's top; from the winch event (136 to 533, rows 169 to 392) and the ``basket`` marker (120
    to 517, 170 to 393) the posts are ABOVE the frame (their feet are at row 167) and what shows is the pulley, the
    cables, the stub's underside and the hanging deck; every one of those things is 38 columns and more inside the
    window's left edge from all four
  - the Shrine's saddle, its niche and the massif behind it stand upper left, paler (``NEAR_PALE``); nothing of the
    Shrine's side comes nearer than 1,150 to this room's floor
  - 43,564 of 1,376,256 pixels show nothing: the wide canvas's top right corner, beyond this room's own plain east part
    (``far_east``), which was laid out for the narrow canvas
  - ``near_rock(cuts=False)``: the Shrine's flight and cleft are built by ITS scene into openings this module leaves;
    from this lay the camera sees that face, so the openings are closed here and the Shrine's side has no flight, no
    cleft and no shrine under the niche until this pass draws them (the roof would be at canvas (140, 70))

WHAT IS LEFT FOR THIS ROOM'S PASS (brief/watch.md): the steps' treads, kerbs and whitewashed nosings (items 2, 6); the
windbreak, the sentry's things, the signal mirror (front piece 11), the whitewashed kerb stones, the thistles (items
4, 5, 6, 7); the rim's lichen and wear (item 9); the whitewash on the lip and on the winch flight; the big sunlit cliff
at the bottom right under a cloud's shadow; the grade, the lights, the walk. And its own audit: the winch's bars stand
5 south of the plan's cut round the winch.

FIRST, BEFORE ANY RENDER: switch ``watch`` to ``ext_wide`` in blockout/rooms.py and re-run its blockout for the wide
canvas (the plan's floors do not move; the walkmesh, cam.json and the front pieces' boxes do), then render from the
module with ``view="watch"``.

WHAT THIS ROOM MUST NOT CHANGE WITHOUT RE-RENDERING THE SHRINE: anything gorge.py computes when ``LAY == "shrine"``
(``WIDER_SHRINE``, the lines, ``near_rock``, ``far_rock``, ``near_bridge``, ``far_bridge``, ``rigging``, ``mist``,
``in_gorge``, ``fade_of``, ``deep_of``, the gorge's Mist colours, ``SUN_LIFT``, ``BED``, ``HANG``) and the kit's gorge
builders. Add keywords that default to what is there, and methods; ``WIDER_WATCH``, ``NEAR_PALE`` and ``far_east`` are
this room's own. Prove it as the Shrine's pass did: ``art.py dry --room shrine --scale 4 --npz`` before and after, and
the three arrays of out/shrine/render_dry.npz the same.
"""
import json
import os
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

os.environ["HG_GORGE_LAY"] = "watch"          # THIS ROOM'S OWN LAY of the gorge (gorge.py: WIDER_WATCH), chosen before the import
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

WIDE = (768, 448)          # the canvas this room's lay is judged on (the ``ext_wide`` preset: the same camera): ``where`` prints its columns
_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def where(name, p):
    """Print where a point of THE SHRINE'S frame lands in this room's frame and on its canvas."""
    q = G.to_scene(np.asarray(p, float))
    rel = np.array([q[0] - _POS[0], q[2] - _POS[1], q[1] - _POS[2]])
    t = rel @ _FW
    c = WIDE[0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t
    r = WIDE[1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t
    print(f"AT {name}: this room's ({q[0]:.0f}, {q[1]:.0f}, {q[2]:.0f}) -> column {c:.0f}, row {r:.0f}")


def main():
    G.near_rock(cuts=False)                   # (the Shrine's flight and cleft are its scene's own: closed here until this pass draws them)
    G.far_rock()
    G.far_east()
    G.near_bridge()
    G.far_bridge()
    G.rigging(basket_at=0.9)                  # the basket just off this room's lip (its brief, item 3)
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
    print("THE GAP in this room's lay: %.0f from the stub's end to this side's lip (a person is %.0f); the bridge's span %.0f" % (GG.gap()[0], K.PERSON, GG.gap()[1]))
    where("the Shrine's south post (its head)", P["posts"][0]["head"])
    where("the Shrine's shrine roof (the saddle's back)", (-550.0, 325.0, 1059.0))
    where("the massif over the niche", (-550.0, 470.0, 1700.0))
    print("THIS ROOM'S PLAN: the far post at", PLN.POST, "the winch at", PLN.WINCH, "the rim", PLN.H_RIM, "the ledge", PLN.H_LEDGE)
    MATS = GG.materials(K.materials(), MIST_VALUE)
    K.build(MBS, MATS)
    K.sunlight(S, lift=GG.SUN_LIFT)
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.render()


main()
