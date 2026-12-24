"""Who stands where, and where something is to be looked at: one table for the scene file (wire.py), the player (play.py) and the
checks. ``col`` is a canvas column, ``T`` the distance across the road from its middle (back positive), both on the ground.

The texts are in counterpane.field.toml, joined to these rows by name. ``night``: None = always there, 0 = while all are awake,
1 = in the night when all is asleep. The middle of the road is kept free: whatever is looked at lies to one side of it.

    python3 spots.py       how much free ground there is at each
"""
from __future__ import annotations

import numpy as np

import hats
import layout as L

SPAWN = dict(col=214, T=-60, face=0)                             # on the first bed, looking out at whoever looks in
BESIDE = dict(col=2053, T=-22, face=164)                         # at the feet of the one asleep in the last bed; the other one stays there

#           name          who (an [[npc]] preset)   col        T        face  night how tall
PEOPLE = [("Mage", "black_mage", hats.MAGE[0], hats.MAGE[1], 24, 0, 480),
          ("Quina", "quina", 1312, -190, 52, 0, 455),
          ("Other", "vivi", BESIDE["col"], BESIDE["T"], BESIDE["face"], 1, 350)]

# places the view goes to when somebody has lain down
MARKS = [("first_bed", SPAWN["col"], SPAWN["T"]), ("the_crest", 1602, 0), ("the_hats", 745, 0)]

#           name          col0  col1    T0    T1   night
LOOK = [("lamp", 168, 212, 95, 330, None),
        ("under_bed", 222, 268, -330, -165, None),
        ("sheep", 414, 462, 90, 340, None),
        ("hats", 604, 656, 230, 470, None),
        ("near_hat", 848, 904, -330, -130, None),
        ("tape", 1076, 1132, 230, 470, None),
        ("button", 1136, 1184, -400, -200, None),
        ("needle", 1160, 1200, 230, 400, None),
        ("thimble", 1196, 1240, -330, -120, None),
        ("hole", 1352, 1414, -120, 20, None),
        ("hand", 1574, 1632, 40, 220, None),
        ("squares", 1796, 1846, -330, -130, None),
        ("eye", 1880, 1940, 40, 260, None),
        ("post", 2150, 2184, -340, -140, None)]
# which way one looks at them (a facing byte; 128, away from the camera, where nothing is said): for the pictures only
FACE = dict(under_bed=128, near_hat=0, button=52, thimble=204, hole=0, post=204, squares=204, eye=164, hand=160, sheep=160)
# these two are no [[event]]: wire.py writes their corners into the logic file, where the row that needs them has a mark
NEW_HAT = ("new_hat", 710, 786, -350, 170)                       # a [[cutscene]], only while all is asleep; all round it, for one comes from either side
LIE_DOWN = ("lie_down", 2106, 2146, -340, -140)                  # the [[choice]]


def ground(col, T):
    p = L.at(col, T)
    return [int(round(p[0])), int(round(p[2]))]


def corners(col0, col1, T0, T1):
    """Four corners on the ground, in turn (front left, front right, back right, back left): convex."""
    return [ground(col0, T0), ground(col1, T0), ground(col1, T1), ground(col0, T1)]


def close_ring(n=8, r=118.0):
    """The ground that a grown hat stands on (floor.STAND's disc, seen from above)."""
    x, _, z = hats.foot(hats.MAGE)
    a = (np.arange(n) + .5) / n * 2 * np.pi
    return [[int(round(x + r * np.cos(t))), int(round(z + r * np.sin(t)))] for t in a]


if __name__ == "__main__":
    import floor
    from scipy import ndimage
    x, z, mid, _ = floor.region()
    d = ndimage.distance_transform_edt(np.pad(mid, 1))[1:-1, 1:-1] * floor.G
    X, Z = np.meshgrid(x, z)

    def edge(p):
        return d[int(round((p[1] - z[0]) / floor.G)), int(round((p[0] - x[0]) / floor.G))]

    def passes(p, reach):
        """How wide the way past somebody is, before and behind them, for a leader's middle (their reaches kept)."""
        j = int(round((p[0] - x[0]) / floor.G))
        on = np.nonzero(mid[:, j])[0] * floor.G + z[0]
        return max(0, p[1] - reach - on.min()), max(0, on.max() - p[1] - reach)

    for n, q in (("spawn", SPAWN), ("beside", BESIDE)):
        print(f"{n:14s} {ground(q['col'], q['T'])}  {edge(ground(q['col'], q['T'])):4.0f} from the edge of where one can stand")
    for n, who, col, T, face, night, tall in PEOPLE:
        p = ground(col, T)
        a, b = passes(p, 96 + {"black_mage": 104, "quina": 80, "vivi": 56}[who])
        print(f"{n:14s} {p}  {edge(p):4.0f} from the edge of where one can stand; the way past: {a:.0f} in front, {b:.0f} behind")
    for row in LOOK + [NEW_HAT, LIE_DOWN]:
        n, a, b, c, e = row[:5]
        q = np.array(corners(a, b, c, e), float)
        m = (X >= q[:, 0].min()) & (X <= q[:, 0].max()) & (Z >= q[:, 1].min()) & (Z <= q[:, 1].max())
        print(f"{n:14s} {np.ptp(q[:, 0]):4.0f} x {np.ptp(q[:, 1]):4.0f}, of it {(m & mid).sum() / m.sum():4.0%} can be stood on")
