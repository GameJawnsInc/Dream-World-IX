"""The ground plan of Vivi's house, shared by the render (bl_scene.py) and the field wiring (wire_field.py).

Positions are (east, north) in FF9 world units: north is INTO the picture, the camera stands to the south.
FF9's own (x, z) is exactly (east, north). numpy only, so it loads outside Blender too.
"""
import math

import numpy as np


def smooth_path(pts, per=8):
    """Catmull-Rom through the points: (K, d) -> ((K-1)*per+1, d)."""
    p = np.asarray(pts, np.float64)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = q[i], q[i + 1], q[i + 2], q[i + 3]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-1])
    return np.array(out)


HC = np.array([110.0, 400.0])                 # house centre on the ground
PHI = math.radians(-12.0)                      # the door looks a little west of straight at the camera
DOOR_DIR = np.array([math.sin(PHI), -math.cos(PHI)])
WALL_R = 640.0
WALL_H = 880.0
DOOR0 = HC + DOOR_DIR * (WALL_R + 20)          # the foot of the door
DECK_R = 1040.0                                # the plank deck's outer edge, from the house centre
DECK_HALF = math.radians(84.0)                 # and how far round the house it wraps, either side of the door
PATH = np.array([(-420, -3400), (-330, -2500), (-40, -1950), (230, -1480), (210, -1050), (60, -700),
                 tuple(DOOR0 + DOOR_DIR * 160)], float)
PATH_S = smooth_path(PATH, 12)


def path_halfwidth(t):
    """Half the painted path's width, t = 0 at the bottom of the picture to 1 at the door."""
    return 300.0 - 70.0 * np.asarray(t, float)


def walk_strip(start_north=-2880.0, inset=25.0):
    """The walkable floor as a ribbon: [(left, right), ...] pairs of (east, north), from the bottom of the
    picture up the path, across the deck, to the door. ``inset`` keeps it just inside the painted edge;
    the engine keeps the player's centre a further 80 units in from any walkmesh edge."""
    pts = PATH_S[PATH_S[:, 1] >= start_north]
    first = np.array([np.interp(start_north, PATH_S[:, 1], PATH_S[:, 0]), start_north])
    pts = np.vstack([first, pts, DOOR0 + DOOR_DIR * 100, DOOR0 + DOOR_DIR * 45])
    tan = np.gradient(pts, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nor = np.stack([-tan[:, 1], tan[:, 0]], -1)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    t = arc / arc[-1]
    hw = path_halfwidth(t) - inset
    on_deck = np.hypot(pts[:, 0] - HC[0], pts[:, 1] - HC[1]) < DECK_R + 60
    hw = np.where(on_deck, np.minimum(hw, 215.0), hw)
    hw[-1] = 175.0
    return [(tuple(p + n * w), tuple(p - n * w)) for p, n, w in zip(pts, nor, hw)], pts
