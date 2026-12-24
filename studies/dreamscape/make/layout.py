"""Counterpane: the one place that says where everything is.

The camera, the road (a quilt that runs off a bed and through a dream), the zones, the layers and how far each one
follows the view. The scene, the walkmesh, the cutter, the preview and the checks all read this file, so the picture and
the floor cannot drift apart.

World axes are the kit's: x east (right on screen), y up, z north (away from the camera). ``bl(v)`` turns a world point
into Blender's axes at 1/100. ``xw(c)`` is the world x that stands under canvas column ``c`` on the road's centre line.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
REPO = STUDY.parents[1]
sys.path.insert(0, str(REPO / "ff9mapkit"))
from ff9mapkit.scene import cam as C                       # noqa: E402
from ff9mapkit.scene import guide as G                     # noqa: E402

NAME, KEY, FIELD_ID = "DR_COUNTERPANE", "counterpane", 31800
OUT = STUDY / "out"
ROOM = STUDY / NAME
ART = ROOM / "art"

# ---------------------------------------------------------------- the camera
W, H, S = 2304, 448, 4                 # canvas, game px; the art is S texels a game px
WINDOW = (398, 224)                    # what the owner's screen shows of it
PITCH, DISTANCE, PROJ, DEPTH_OFFSET = 28, 19400, 2100, -3182
AIM = 324                              # the engine centres the view on this height over the leader's feet
PERSON, WIDE = 530, 230               # the tallest who stand here; the dreamer is 350 tall
KV = C.K_VSCALE


def camera():
    return G.make_camera(PITCH, DISTANCE, proj=PROJ, range_wh=(W, H), depth_offset=DEPTH_OFFSET,
                         viewport=C.scroll_bounds((W, H)))


CAM = camera()
_f = C.canvas_projector(CAM, depth=True)


def canvas(x, y, z):
    """World point(s) -> (column, row, engine depth). Works on arrays."""
    cx, cy, res = _f_np(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
    return cx, cy, res / 4.0 + DEPTH_OFFSET


def _f_np(x, y, z):
    (r00, r01, r02), (r10, r11, r12), (r20, r21, r22) = CAM.Rf()
    t0, t1, t2 = CAM.t
    v1 = -y
    a0 = r00 * x + r01 * v1 + r02 * z + t0
    a1 = r10 * x + r11 * v1 + r12 * z + t1
    a2 = r20 * x + r21 * v1 + r22 * z + t2
    return a0 * PROJ / a2 + W / 2, H / 2 + a1 * PROJ / a2, a2


def basis():
    """The camera in Blender's axes: (location, right, up, forward), each a 3-tuple."""
    d = C.decompose(CAM)
    Ro = C.mm(C.F, C.mm(d["R_ortho"], C.F))
    pos = d["C"]
    ax = [bl_dir(r) for r in Ro]
    return bl(pos), ax[0], ax[1], ax[2]


def bl(v):
    return (v[0] * 0.01, v[2] * 0.01, v[1] * 0.01)


def bl_dir(v):
    return (v[0], v[2], v[1])


def view_top_left(aim_col, aim_row):
    """The game's window for a leader whose aim point is at (col, row): its left column and top row."""
    return (min(max(aim_col - WINDOW[0] / 2, 0), W - WINDOW[0]), min(max(aim_row - WINDOW[1] / 2, 0), H - WINDOW[1]))


# ---------------------------------------------------------------- the road
Z0 = -1770.0                           # the road's usual centre line
PX = 1.0 / float(canvas(1000, 0, Z0)[0] - canvas(0, 0, Z0)[0]) * 1000.0      # world units a game px, on that line


def xw(c):
    return (np.asarray(c, float) - W / 2) * PX


def cw(x):
    return np.asarray(x, float) / PX + W / 2


#          col   up    back  front   zc     up: the centre line's height; back, front: half widths; zc: its z
_ROAD = [(60, 0, 430, 430, -1500),
         (282, 0, 430, 430, -1500),
         (396, 0, 520, 540, -1700),
         (480, -40, 660, 620, -1770),
         (570, -90, 880, 780, -1790),
         (680, -120, 940, 840, -1790),
         (800, -120, 900, 820, -1790),
         (905, -90, 720, 680, -1780),
         (1000, -40, 580, 580, -1770),
         (1120, 0, 560, 580, -1770),
         (1240, 20, 590, 620, -1760),
         (1340, 60, 560, 560, -1750),
         (1450, 230, 520, 520, -1740),
         (1545, 480, 500, 500, -1740),
         (1602, 560, 500, 500, -1740),
         (1665, 480, 500, 500, -1750),
         (1750, 220, 520, 540, -1770),
         (1840, 60, 470, 470, -1780),
         (1940, 0, 450, 450, -1770),
         (2024, 0, 440, 440, -1700),
         (2088, 0, 430, 430, -1500),
         (2244, 0, 430, 430, -1500)]
_r = np.array(_ROAD, float)
_rx = xw(_r[:, 0])
UP = PchipInterpolator(_rx, _r[:, 1], extrapolate=True)
BACK = PchipInterpolator(_rx, _r[:, 2], extrapolate=True)
FRONT = PchipInterpolator(_rx, _r[:, 3], extrapolate=True)
ZC = PchipInterpolator(_rx, _r[:, 4], extrapolate=True)

# the two beds: the same one, mirrored. x of the head end, x of the foot end, the mattress's top
BED_TOP = 400.0
BED_L = dict(head=float(xw(92)), foot=float(xw(280)), sign=1)
BED_R = dict(head=float(xw(2212)), foot=float(xw(2024)), sign=-1)
SLOPE = 660.0                          # how far the quilt takes to come down off the bed

# the hand: it pinches the quilt's back edge and pulls
PINCH = dict(x=float(xw(1602)), z=float(ZC(xw(1602)) + 500), up=430.0, reach=1150.0)

# the hole in the quilt (a torn patch one can look down through)
HOLE = dict(x=float(xw(1382)), z=-2010.0, rx=230.0, rz=150.0)


# the quilt's two ends (it is thrown back at the first bed, folded down at the last), and who lies under the last one
QUILT = (BED_L["head"] + 430.0, BED_R["head"] - 430.0)
SLEEPER = dict(x=BED_R["head"] - 700.0, z=-1330.0, rx=330.0, rz=170.0)
BREATH = 0.0                                                   # 0 breathed out, 1 in: the lump's picture is drawn eight times


def at(col, T, up=0.0):
    """The point of the road under canvas column ``col``, T across it (back positive), ``up`` above the cloth."""
    x = float(xw(col))
    z = float(ZC(x)) + T
    return np.array([x, float(height(x, z)) + up, z])


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def bed_lift(x):
    x = np.asarray(x, float)
    a = _smooth((BED_L["foot"] + SLOPE - x) / SLOPE)
    b = _smooth((x - (BED_R["foot"] - SLOPE)) / SLOPE)
    return BED_TOP * np.maximum(a, b)


#           along (the head's end positive), across (back positive), height, half length, half width
_BODY = [(150, 10, 232, 190, 150), (-60, 20, 196, 190, 150), (-150, -78, 150, 150, 110), (-262, 6, 92, 130, 100)]


def lump(x, z, breath=None):
    """Somebody small, asleep on their side under the quilt: shoulder, hip, knees, feet."""
    b = BREATH if breath is None else breath
    a, t = np.asarray(x, float) - SLEEPER["x"], np.asarray(z, float) - SLEEPER["z"]
    out = 0.0
    for k, (ca, ct, h, ra, rt) in enumerate(_BODY):
        g = [.115, .075, .02, 0.0][k] * b
        r = np.hypot((a - ca) / (ra * (1 + .25 * g)), (t - ct) / (rt * (1 + .4 * g)))
        out = out + (h * (1 + g) * np.exp(-1.05 * r ** 2.7)) ** 5
    return out ** .2


def pinch_lift(x, z):
    x, z = np.asarray(x, float), np.asarray(z, float)
    r = np.hypot((x - PINCH["x"]) * 0.80, z - PINCH["z"])
    return PINCH["up"] * np.exp(-(r / (0.30 * PINCH["reach"])) ** 1.05)


def height(x, z):
    """The floor: what the walkmesh and the feet follow (the small wrinkles of the cloth are not in it)."""
    x = np.asarray(x, float)
    return UP(x) + bed_lift(x) + pinch_lift(x, z)


# ---------------------------------------------------------------- the layers
# follow: how much of the view's movement the layer goes along with (1 = fixed on the screen, 0 = part of the room,
# below 0 = nearer than the room). The engine's parallax is exactly this (script op 0x5D, 256 = 1).
FOLLOW = dict(cosmos=0.85, iris=0.72, cloth=0.60, mid=0.45, hills=0.28, plate=0.0, near=-0.35)


def rest():
    """The window's left column and top row at which every parallax layer stands where it was drawn."""
    return (W - WINDOW[0]) / 2.0, (H - WINDOW[1]) / 2.0


def shift(follow, left, top):
    l0, t0 = rest()
    return (left - l0) * follow, (top - t0) * follow


def extent(follow, wide=440, tall=224, slack=6):
    """The part of the canvas a layer must cover: (x0, y0, x1, y1). ``wide`` allows for screens wider than the owner's;
    the view's target may run 39 columns past the ends (the scroll bounds are the old 320 screen's)."""
    l0, t0 = (W - wide) / 2.0, (H - tall) / 2.0
    a, b = l0 * follow, t0 * follow
    if follow < 0:
        a += 39 * follow
    return (math.floor(a) - slack, math.floor(b) - slack, math.ceil(W - a) + slack, math.ceil(H - b) + slack)


def window_col(follow, col_on_layer, left):
    """Where a layer's column shows in the window whose left column is ``left``."""
    return col_on_layer + shift(follow, left, 0)[0] - left


if __name__ == "__main__":
    for n, f in FOLLOW.items():
        print(f"{n:8s} follow {f:5.2f}  extent {extent(f)}")
    for c in (100, 260, 396, 700, 1060, 1300, 1602, 1750, 1940, 2040, 2200):
        x = float(xw(c))
        z = float(ZC(x))
        y = float(height(x, z))
        cx, cy, d = canvas(x, y, z)
        ax, ay, _ = canvas(x, y + AIM, z)
        l, t = view_top_left(float(ax), float(ay))
        print(f"col {c}: x {x:7.0f} z {z:6.0f} y {y:6.0f} -> canvas ({cx:6.1f},{cy:6.1f}) depth {d:5.0f}  window {l:5.0f},{t:4.0f}")


def unproject(col, row, z):
    """The world point at depth z that stands on canvas (col, row)."""
    (r00, r01, r02), (r10, r11, r12), (r20, r21, r22) = CAM.Rf()
    t0, t1, t2 = CAM.t
    # a0*P = (col-W/2)*a2 ; a1*P = (row-H/2)*a2 with a = R(x,-y,z)+t : two linear equations in x and y
    c, r = (col - W / 2) / PROJ, (row - H / 2) / PROJ
    A = np.array([[r00 - c * r20, -(r01 - c * r21)], [r10 - r * r20, -(r11 - r * r21)]])
    b = -np.array([(r02 - c * r22) * z + t0 - c * t2, (r12 - r * r22) * z + t1 - r * t2])
    x, y = np.linalg.solve(A, b)
    return np.array([x, y, z])
