"""HG_TOWER (31713) -- the Signal Tower, the ART PASS: the tip of the Spur, a tower of ship's timber with a great mirror
on top, standing against nothing but cloud.

    py studies/aerie-campaign/artpass/art.py render --room tower [--spp 160] [--res 100] [-- --mirror 0] [-- --tilt 14]

Same camera (out/tower/cam.json: the campaign's LOW one, pitch 6, looking east), same ground plan (plans/tower.py: one
level at -1400, one door, Lotte, four look-at spots, five markers). Only the picture changes.

THE GAME'S WINDOW (art.py window --room tower): rows 224 to 447 of the canvas and all its columns, FROM EVERYWHERE ON
THE FLOOR: the room has one frame. The horizon is row 127: no sky is ever shown, the tower stands against the Mist 18,000
to 60,000 off, and rows 0 to 223 are painted for nobody (a plain far Mist, a plain low sky with cumulus).

THE ROOM IS TURNED (the plan's docstring): the camera looks EAST, so the picture's right is the story's south and its
depth is the story's east. A story direction (east, north) is this plan's (-north, east): the campaign's one sun, which
travels (0.55, 0.30, -0.78) in the story's frame, travels (-0.30, 0.55, -0.78) here: from behind the viewer's right
shoulder, into the picture and a little left. The wind blows the same way, turned ``--veer`` degrees further left
(the brief: so pennants and hoists show their length).

The brief (brief/tower.md) in its own order:
  1. the Mist: a level floor of cloud PAINTED IN THE CAMERA'S OWN FRAME (``build_sea``): long swells drawn out across the
     picture, each band thinner the further off, lit toward its crest and shaded at its foot (``--saw``), paling toward the window's top;
     two far pinnacles, unlike in size and distance, both right of the tower. No puffs, no ripples, no horizon in the window
  2. the tower: four ribs for legs, splayed, on stone pads with iron shoes; four bays of thin cross-braces of hull plank,
     pink and bare, an iron strap and a bolt at every crossing; the deck with a plank fascia and the cream stripe; the
     ship's bulwark on three sides; the red swallowtail from the deck's pole, a hoist of three code flags from a short yard under it
  3. the mirror (front piece 10): a disc of polished plating in an iron-bound rim on trunnions in a timber yoke on a
     turntable, a toothed quadrant on its right for the chains, a riveted patch, dents. It glows ('pane'): its upper part
     the sun thrown back, its lower half pale sky. The flare round it is a LAYER (out/tower/shafts.json, art.py shaft)
  4. the crank: the helm wheel on trestles, worn spokes, the handles' ends dabbed white, the drum, two chains up through
     a sheave at the deck's corner to the quadrant
  5. the signal mast: a spar in a stone socket, stays of tarred rope, a yard with two hoists of code flags (red, yellow,
     blue, white: they glow, so they stay bright edge-on to the sun), the locker of rolled flags
  6. the wind: pennant, hoists, smoke and thistles all go left and away
  7. the log desk: a hooded desk whose top slopes to the viewer, the book open with ruled columns, a chest of filled
     logs, a shuttered lantern. It stands 200 right of the plan's spot: at the look-at zone's middle the player would
     stand in front of it
  8. the left third: the tip's kerb, the mast, cloud
  9. the path: two lines of whitewashed stones leading off right, the worn track between
 10. thistles thick along the back of the band and round the tower's feet
 11. the cliff under the lip: thin hard beds in shade, 17 rows of it

``--mirror 0`` leaves the mirror out (the plate the logic pass needs under a tilted mirror layer); ``--tilt`` tips it.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()
import bl_block as BB  # noqa: E402
import planlib as PL  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

SUN = dict(energy=5.8, colour=(1.0, 0.94, 0.85), sky="#9db0f0", sky_strength=0.7)
WARM = K.SPUR_WARM                  # the room's grade (finish --warm): the kit takes it back out of the Mist. Change the two together
# one cloud's shadow [(x, n, up, rx, rn, strength)]: over the path's end and the lean-to, so the light stays on the tower
CLOUDS = [(2050.0, -900.0, -1400.0, 700.0, 900.0, 0.38)]

ARGS = {"mirror": 1.0, "tilt": 0.0, "lift": 0.0, "cloud": 1.0, "bounce": 0.5, "red": 3.2, "grey": 0.35, "flag": 1.0, "cloths": 1.0, "hot": 3.2, "mistv": 1.0,
        "sky": 0.8, "veer": 22.0, "hard": 1.0, "swell": 1.0, "pale": 0.3, "saw": 0.45, "band": 0.13, "uneven": 1.0, "trough": 0.4, "crest": 0.35,
        "yard": 230.0, "back_bleach": 1.0, "clear_smoke": 1.0,
        "smoke": 900.0, "smoke_opacity": 0.6, "smoke_rise": 0.6, "pin_ledges": 0.85, "pin_crown": 1.6,
        "slab": 1.0, "slab_notch": 10.0, "slab_cut": 28.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("tower")
PM = S.room.plan()
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
P10 = PIECE["mirror"]
F = float(PM.FLOOR_H)               # the floor: every height is F plus a height above it
TX, TZ = PM.TOWER
BHW, THW = float(PM.BASE_HW), float(PM.TOP_HW)
DK = F + float(PM.DECK)
DHW = THW + 70.0
MIST = F - 4000.0                   # the Mist's surface: 4,000 under the Spur's top, as the Yard and the Gate have it
SWELL = 340.0
SEA = MIST + 1.5 * SWELL            # where the painted floor lies (the height kit.mist_fade counts on)
MIST_VALUE = ARGS["mistv"]
MBS = {}
FACES = {}

# the story's frame turned into this plan's: (east, north) -> (-north, east)
SUN_T = np.array([-K.SUN[1], K.SUN[0], K.SUN[2]])
_a = math.atan2(-SUN_T[0], SUN_T[1]) + math.radians(ARGS["veer"])
WIND = np.array([-math.sin(_a), math.cos(_a), 0.0])           # the room's wind: the sun's way, veered left
SIDE = np.cross(UP, WIND)


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))
CPOS = np.array([_POS[0], _POS[2], _POS[1]])                 # the camera in (x, n, up)
CFW, CVT, CRT = (np.array([v[0], v[2], v[1]]) for v in (_FW, _VT, _RT))
GW, GH = S.cam["range"]
PROJ, KK = float(S.cam["proj"]), float(S.cam["k"])


def where(name, p):
    rel = np.asarray(p, float) - CPOS
    t = rel @ CFW
    c = GW / 2.0 + PROJ * (rel @ CRT) / t
    r = GH / 2.0 - PROJ * KK * (rel @ CVT) / t
    print(f"AT {name}: ({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}) -> column {c:.0f}, row {r:.0f}")
    return c, r


def ray(c, r):
    """The sight line through canvas column c, row r (arrays): its direction, forward part 1."""
    c, r = np.asarray(c, float), np.asarray(r, float)
    return CFW + ((c - GW / 2.0) / PROJ)[..., None] * CRT + ((GH / 2.0 - r) / (PROJ * KK))[..., None] * CVT


def length_of(line):
    p = np.asarray(line, float)
    return float(np.hypot(*np.diff(p, axis=0).T).sum())


def fhf(x, n):
    return F + 0.0 * np.asarray(x, float)


# --------------------------------------------------------------------------- the land
# the spur's lip, walked from the tip's back round its front and off toward the yard: the drop is on its right
LIP = [(-850.0, 600.0), (-1150.0, 50.0), (-1240.0, -500.0), (-1235.0, -1100.0), (-1240.0, -1400.0), (-1165.0, -1720.0), (-960.0, -1945.0),
       (-720.0, -1985.0), (520.0, -1985.0), (930.0, -1905.0), (1130.0, -1815.0), (1350.0, -1785.0), (1800.0, -1820.0), (3000.0, -1900.0),
       (5200.0, -1960.0)]
BACK = [(5200.0, 1500.0), (3600.0, 1650.0), (2700.0, 1380.0), (2050.0, 1480.0), (1500.0, 1180.0), (1000.0, 1230.0), (500.0, 960.0), (60.0, 1040.0),
        (-300.0, 860.0), (-620.0, 800.0)]
OVER = 5.0
PATH = [(3200.0, -1450.0), (1300.0, -1375.0), (800.0, -1250.0), (300.0, -1000.0), (-100.0, -830.0), (-250.0, -720.0)]
WAYS = [PATH, [(100.0, -1150.0), (-500.0, -1300.0), (-950.0, -1450.0)], [(300.0, -1000.0), (330.0, -760.0)], [(700.0, -1200.0), (860.0, -860.0)],
        [(-250.0, -900.0), (-750.0, -900.0)]]
DESK = (PM.LOGBOOK[0] + 200.0, PM.LOGBOOK[1])       # 200 right of the plan's spot (the docstring, 7)
LEAN = (1345.0, 1745.0, -950.0, -520.0)             # Lotte's lean-to: x0, x1, n0, n1
LOCKER = (-865.0, -300.0)
BRAZIER = (640.0, -470.0)


class HardBeds(K.GaleStrata):
    """THIN BEDS ARE HARD (the Roost's second follow-up, copied from ``gate.py``): the village's bed has a foot weathered
    back, a top worn round and a swell whatever its thickness; on thin beds that is a stack of pillows."""
    hard = 0.0

    def offset(self, X, Hh):
        X, Hh = np.broadcast_arrays(np.asarray(X, float), np.asarray(Hh, float))
        o = super().offset(X, Hh)
        if self.hard <= 0:
            return o
        k, p = self.bed(X, Hh)
        w = self.hard
        ledge = np.maximum(self.ledge_floor + 0.9 * B.fbm(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + w * 0.67 * np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + w * 18.0 * sm((p - 0.82) / 0.18)
        return o - w * 0.75 * 30.0 * (B.fbm(X / 110.0 + self.seed, Hh / 110.0, 4, 77) - 0.5)


class SlabBeds(HardBeds):
    """SQUARE SLABS (the fourth polish pass; the Roost's ``SlabBeds``, copied, not imported, with a smaller parting for
    these thinner beds). Hard beds still keep a third of the village's undercut over the bed's lower quarter and a
    worn top: under the lip, at the game's size, each bed read as a rounded roll. This takes the village's profile out
    whole and gives each bed a square face with a narrow dark parting ``notch`` high and ``cut`` deep at its foot, a
    small ``bevel`` at its top, less ``rough``. The same beds at the same heights (nothing more is drawn from any
    stream). ``slab 0`` gives the hard beds back."""
    notch, cut, bevel, rough = ARGS["slab_notch"], ARGS["slab_cut"], 4.0, 9.0

    def offset(self, X, Hh):
        if ARGS["slab"] <= 0:
            return super().offset(X, Hh)
        X, Hh = np.broadcast_arrays(np.asarray(X, float), np.asarray(Hh, float))
        o = K.GaleStrata.offset(self, X, Hh)
        k, p = self.bed(X, Hh)
        fb = B.fbm
        ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + 18.0 * sm((p - 0.82) / 0.18)
        o = o - 26.0 * (1.0 - self.sheer) * (0.5 - p)
        sw = fb(X / 110.0 + self.seed, Hh / 110.0, 4, 77) - 0.5
        o = o - 30.0 * sw + self.rough * sw
        if self.proud.any():
            pr = self.proud[k] * self._there(X, k) * sm(p / 0.07)
            o = o + pr * 0.45 * (sm((p - 0.6) / 0.4) - sm((p - 0.9) / 0.1))
        th = (self.beds[k + 1] - self.beds[k])
        return o - self.cut * (1 - sm(p * th / self.notch)) - self.bevel * sm((p - 0.9) / 0.1)


def build_faces():
    """Under the lip: THE SUN IS BEHIND THE CAMERA, so this face is in the sun (the brief's 'in shade' is for a sun the
    room does not have): thin hard beds standing a little further out as they fall, each throwing its own hairline of
    shadow. The canvas ends 130 under the front lip: 17 rows of it are ever shown. (A proud bed with the face set back
    under it, the path's shelf, drew a dark band and under it a pale strip that read as a lower ledge.)"""
    # (the fourth polish: square slabs, SlabBeds, the same beds at the same heights; ``slab 0`` = the hard beds)
    st = SlabBeds(np.random.default_rng(31713110), 2700.0, length_of(LIP), z0=F - 2600.0, proud_out=(14.0, 34.0), flutes=0.3, out=(-14.0, 20.0), rain=0.9,
                  joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0, sheer=0.8, unjointed=1.0, band=(34.0, 120.0), cracks=0.6, proud=0.2)
    st.hard = ARGS["hard"]
    FACES["front"] = K.cliff(mb, np.random.default_rng(31713101), LIP, F - 2600.0, fhf, side="right", hang=True, st=st, batter=0.07, relief=22.0,
                             facets=(300.0, 800.0), corner=46.0, step=6.0, pin=42.0, lichen=0.1, streaks=0.5, shade=(F - 320.0, F - 1700.0, 0.8), value=0.9)


def build_floor():
    """The spur's top: swept earth over the bare bed, rock showing through toward the lip and behind the band, paler where
    feet go (the path in from the yard, the track to the tip, to the crank, the desk and the mast)."""
    f = FACES["front"]
    lip = [tuple(p) for p in (f.line + OVER * f.nrm)[::2]]
    poly = lip + BACK

    def parts(X, N):
        rock, g = K.limestone_floor(X, N, pale=0.4, joints=0.9, seed=11, turn=14.0)
        n1 = B.fbm(X / 210.0, N / 210.0 + 7, 2, 23)
        ways = np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS])
        worn = np.clip(1 - (ways - 60.0) / 170.0, 0, 1) * (0.65 + 0.6 * n1)
        foot = np.clip(1.0 - np.hypot(X - TX, N + 700.0) / 520.0, 0, 1) * 0.6
        band = sm((-560.0 - N) / 120.0) * (0.18 + 0.18 * B.fbm(X / 330.0 + 5, N / 330.0, 2, 41))       # the band itself: walked, but less than the ways (at 0.42 the track did not show)
        worn = np.clip(np.maximum.reduce([worn, foot, band]), 0, 1)
        d_lip = K.path_dist(X, N, LIP)
        dust = np.clip(1 - np.abs(N + 640.0) / 110.0, 0, 1) * 0.6
        earth = K.swept_colour(X, N, worn=worn, dust=np.clip(dust, 0, 1))
        bare = np.clip(sm(1 - (d_lip - 50.0) / 200.0) * (0.35 + 1.1 * B.fbm(X / 150.0 + 3, N / 150.0, 3, 31)), 0, 1)
        behind = sm((N + 420.0) / 420.0) * (0.45 + 0.9 * B.fbm(X / 260.0 + 11, N / 260.0, 3, 37))          # behind the band: more rock, less broom
        bare = np.clip(np.maximum(bare, behind), 0, 1)
        e = 1 - bare
        col = K.lerp(rock * 0.96, earth, e[..., None])
        return col, g * (1 - e), e * (1 - np.clip(worn * 1.5, 0, 1)) * (1 - sm((N + 620.0) / 200.0))

    K.plan_floor(mb, poly, lambda X, N: F - 9.0 * parts(X, N)[1], lambda X, N: parts(X, N)[0], step=12.5, mat="earth",
                 uv=lambda X, N: np.stack([parts(X, N)[2], np.zeros(np.shape(X))], -1))


def build_kerb():
    """Whitewashed kerb stones along the lip: flat on the front (they lie before whoever stands at the floor's front
    edge), a hand taller round the tip, where they stand beside the floor; and the path's back line leading off right."""
    rng = np.random.default_rng(31713120)
    f = FACES["front"]
    ln = f.line - 40.0 * f.nrm
    tip = [tuple(p) for p in ln if p[0] < -1080.0 and p[1] < 300.0 and p[1] > -1560.0]
    front = [tuple(p) for p in ln if not (p[0] < -1080.0 and p[1] > -1560.0) and p[0] < 3300.0 and p[1] < -1000.0]
    K.white_kerb(mb, rng, front, z=F - 2.0, spacing=118.0, size=(86.0, 56.0, 15.0), sink=0.3)
    K.white_kerb(mb, rng, tip, z=F - 2.0, spacing=118.0, size=(84.0, 58.0, 44.0), sink=0.3)
    K.white_kerb(mb, rng, [(1110.0, -1010.0), (1320.0, -1035.0), (2400.0, -1090.0), (3300.0, -1120.0)], z=F - 2.0, spacing=118.0, size=(80.0, 54.0, 30.0))


# --------------------------------------------------------------------------- small builders
def beam(a, b, w, t, col, mat="wood", piece=0, up=None, rng=None, to=None):
    K.timber((to or mb)(mat, piece), [np.asarray(a, float), np.asarray(b, float)], w, t, np.asarray(col, float), up=up, rng=rng)


def one(rng, cols, j=0.05):
    return pick(rng, cols, 1, j)[0]


def bolt(p, r=8.0, piece=0, col="#33343a"):
    A.box(mb("metal", piece), p, (2 * r, 2 * r, 2 * r), hexc(col))


def prism(m, outline, origin, u, v, nrm, t0, t1, col):
    o, u, v, nrm = (np.asarray(a, float) for a in (origin, u, v, nrm))
    k = len(outline)
    ring = lambda t: [o + u * pu + v * pv + nrm * t for pu, pv in outline]  # noqa: E731
    cu, cv = np.mean(np.asarray(outline, float), 0)
    verts = ring(t0) + ring(t1) + [o + u * cu + v * cv + nrm * t0, o + u * cu + v * cv + nrm * t1]
    tris = [(i, 2 * k, (i + 1) % k) for i in range(k)] + [(k + (i + 1) % k, 2 * k + 1, k + i) for i in range(k)]
    quads = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    m.add(verts, col, tris=tris, quads=quads)


def red_cloth():
    """The palette's fresh red for cloth that GLOWS ('pane'): mixed ``grey`` toward its own grey, times ``red`` (the
    Roost's recipe, the Gate's numbers: under the Spur's grade 1.8 and 0.35 landed hex ba2424 for an edge-on pennant)."""
    c = hexc(K.ALX_RED)
    return K.lerp(c, np.full(3, float(c @ np.array([0.2126, 0.7152, 0.0722]))), ARGS["grey"]) * ARGS["red"]


CODE = {"red": None, "yellow": hexc("#e2b33c") * 1.15, "blue": hexc("#2c5c9c") * 1.1, "white": hexc("#efe9dc") * 0.95}


def code(name):
    return red_cloth() if name == "red" else CODE[name] * ARGS["flag"]


def flag(rng, at, w, h, c0, c1=None, tail=0.0, droop=0.1, piece=0):
    """One flag streaming downwind from ``at`` (the middle of its hoist edge): ``w`` long, ``h`` deep, in colour ``c0``
    (and ``c1`` its upper half); ``tail`` > 0 a swallowtail cut that share of its length. It glows ('pane': a flag that
    streams the way the light travels is edge-on to the sun), so its folds are painted."""
    at = np.asarray(at, float)
    s = np.linspace(0, 1, 9)
    ph = rng.uniform(0, 6.28)
    rip = (10.0 + 0.05 * w) * np.sin(s * 6.5 + ph) * s
    ctr = at[None] + WIND[None] * (w * s)[:, None] - UP[None] * (droop * w * s ** 1.7)[:, None] + SIDE[None] * rip[:, None]
    half = h / 2.0 * (1 - (0.5 if tail else 0.12) * s)
    tone = (1.0 + 0.13 * np.sin(s * 6.5 + ph + 1.3))[:, None]
    bands = [(-1.0, 1.0, c0)] if c1 is None else [(-1.0, 0.0, c0), (0.0, 1.0, c1)]
    for e0, e1, c in bands:
        lo, hi = ctr + UP[None] * (e0 * half)[:, None], ctr + UP[None] * (e1 * half)[:, None]
        if tail:
            mid = ctr.copy()
            cut = np.clip((s - (1 - tail)) / tail, 0, 1)
            back = WIND[None] * (-(cut * tail * w * 0.9))[:, None]
            V = np.stack([lo, mid + back, hi], 1)
        else:
            V = np.stack([lo, hi], 1)
        # (``--cloths 0``: none is drawn. What is behind them, for the moving ones: final.py's twin "noflags")
        K.quad_grid(mb("pane", piece) if ARGS["cloths"] > 0 else B.MB(), V, np.broadcast_to((np.asarray(c, float)[None] * tone)[:, None, :], V.shape))


# --------------------------------------------------------------------------- the tower
LEG_TOP = DK - 60.0
LEVELS = [F, F + 215.0, F + 430.0, LEG_TOP]
FACE4 = (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))


def leg_at(sx, sz, h):
    t = np.clip((h - F) / (LEG_TOP - F), 0, 1)
    hw = BHW + (THW - BHW) * t
    return np.array([TX + sx * hw, TZ + sz * hw, h])


def build_tower():
    rng = np.random.default_rng(31713200)
    wood, paint = mb("wood"), mb("paint")
    # the legs: four of the ship's frames, each keeping a little of its curve; a stone pad, an iron shoe
    for sx in (-1, 1):
        for sz in (-1, 1):
            hs = np.linspace(F, LEG_TOP, 7)
            pts = np.array([leg_at(sx, sz, h) + np.array([sx, sz * 0.3, 0.0]) * 22.0 * math.sin(math.pi * (h - F) / (LEG_TOP - F)) for h in hs])
            pts[0, 2] -= 30.0
            K.timber(wood, pts, 50.0, 60.0, one(rng, K.RIB), up=np.array([float(sx), 0.0, 0.0]), rng=rng)
            p0 = leg_at(sx, sz, F)
            A.box(mb("dressed"), (p0[0], p0[1], F + 4.0), (150.0, 150.0, 48.0), one(rng, K.DRY_STONE))
            A.box(mb("metal"), (p0[0], p0[1], F + 52.0), (78.0, 84.0, 44.0), one(rng, K.IRON))
    # girts and thin cross-braces of hull plank in four bays; an iron strap on the leg at every girt, a bolt at every
    # crossing and every end
    for lv in LEVELS[1:]:
        for c1, c2 in FACE4:
            out = np.array([(c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0, 0.0])
            a, b = leg_at(*c1, lv) + out * 22.0, leg_at(*c2, lv) + out * 22.0
            beam(a, b, 18.0, 46.0, one(rng, K.HULL_PINK if rng.uniform() < 0.6 else K.SILVER, 0.06), "paint", rng=rng)
            for q in (a, b):
                bolt(q + out * 12.0 + (b - a) / np.linalg.norm(b - a) * (26.0 if q is a else -26.0), 7.0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                p = leg_at(sx, sz, lv)
                A.box(mb("metal"), p, (64.0, 74.0, 22.0), one(rng, K.IRON))
    # each face in two panels (a light post up its middle), a thin X in every panel of every bay
    for c1, c2 in FACE4:
        out = np.array([(c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0, 0.0])

        def mid_at(h, c1=c1, c2=c2):
            return (leg_at(*c1, h) + leg_at(*c2, h)) / 2
        beam(mid_at(F - 10.0) + out * 22.0, mid_at(LEG_TOP) + out * 22.0, 24.0, 30.0, one(rng, K.SHIP_TIMBER), up=out, rng=rng)
        for h0, h1 in zip(LEVELS[:-1], LEVELS[1:]):
            for ends in ((lambda h: leg_at(*c1, h), mid_at), (mid_at, lambda h: leg_at(*c2, h))):
                for k, (ea, eb) in enumerate((ends, ends[::-1])):
                    a, b = ea(h0 + 28.0) + out * (36.0 + 11.0 * k), eb(h1 - 28.0) + out * (36.0 + 11.0 * k)
                    bare = rng.uniform() < 0.35
                    beam(a, b, 11.0, 27.0, one(rng, K.SILVER if bare else K.HULL_PINK, 0.07), "paint", rng=rng)
                    if not bare and rng.uniform() < 0.35:            # a length of the cream stripe still on it
                        s0 = rng.uniform(0.2, 0.6)
                        beam(a + (b - a) * s0 + out * 2.0, a + (b - a) * (s0 + 0.2) + out * 2.0, 12.0, 11.0, one(rng, K.CREAM, 0.03), "paint", rng=rng)
                m_ = (ends[0]((h0 + h1) / 2) + ends[1]((h0 + h1) / 2)) / 2 + out * 52.0
                A.box(mb("metal"), m_, (26.0, 26.0, 26.0), one(rng, K.IRON))                                # the strap where they cross
    # the deck: beams on the legs' heads, planks, a fascia of hull plank with the cream stripe and a row of rivets
    for sz in (-1, 1):
        beam((TX - DHW, TZ + sz * THW, LEG_TOP + 25), (TX + DHW, TZ + sz * THW, LEG_TOP + 25), 60.0, 70.0, one(rng, K.RIB), rng=rng)
    for sx in (-1, 1):
        beam((TX + sx * THW, TZ - DHW, LEG_TOP + 25), (TX + sx * THW, TZ + DHW, LEG_TOP + 25), 60.0, 70.0, one(rng, K.RIB), rng=rng)
    for i in range(7):
        x = TX - DHW + (i + 0.5) * 2 * DHW / 7
        beam((x, TZ - DHW, DK - 18), (x, TZ + DHW, DK - 18), 2 * DHW / 7 - 6, 36.0, one(rng, K.SILVER + K.HULL_PINK, 0.07), "paint", rng=rng)
    for c1, c2 in FACE4:
        out = np.array([(c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0, 0.0])
        pa = np.array([TX + c1[0] * (DHW + 12), TZ + c1[1] * (DHW + 12), DK - 62.0])
        pb = np.array([TX + c2[0] * (DHW + 12), TZ + c2[1] * (DHW + 12), DK - 62.0])
        beam(pa, pb, 22.0, 118.0, one(rng, K.HULL_PINK, 0.05), "paint", rng=rng)
        beam(pa + UP * 22 + out * 3, pb + UP * 22 + out * 3, 22.0, 26.0, one(rng, K.CREAM, 0.03), "paint", rng=rng)
        for t in np.linspace(0.06, 0.94, 9):
            bolt(pa + (pb - pa) * t + out * 13.0 - UP * 30.0, 6.5)
    # the parapet: the ship's bulwark on the left, the back and the right; its rail
    par = 230.0
    pink = [("#%02x%02x%02x" % tuple(int(round(255 * min(1.0, v) ** (1 / 2.2))) for v in hexc(c_) * 1.12)) for c_ in K.HULL_PINK]
    # (the stronger pass: the back one's inside, which we look at, is in the mirror's shadow and read dark brown behind
    # the yoke; its paint is the sun-bleached pink, as the inside of a bulwark the lookout scrubs, ``--back_bleach``)
    bleach = [("#%02x%02x%02x" % tuple(int(round(255 * min(1.0, v) ** (1 / 2.2))) for v in hexc(c_) * 1.12)) for c_ in K.HULL_BLEACH]
    for c1, c2 in FACE4[1:]:
        pa = np.array([TX + c1[0] * (DHW - 14), TZ + c1[1] * (DHW - 14), DK - 10.0])
        pb = np.array([TX + c2[0] * (DHW - 14), TZ + c2[1] * (DHW - 14), DK - 10.0])
        al = (pb - pa) / np.linalg.norm(pb - pa)
        for o_, a_ in ((pa, al), (pb, -al)):                    # both faces: we look at the back one's inside
            inside = ARGS["back_bleach"] > 0 and (c1, c2) == FACE4[2] and a_ is not al
            K.hull_planks(mb, rng, o_, a_, UP, float(np.linalg.norm(pb - pa)), par, upright=True, plank=64.0, stripe="line", stripe_at=0.62, stripe_w=30.0,
                          rivets=None, thick=8.0, colours=bleach if inside else pink, bare=0.08 if inside else 0.2)
        beam(pa + UP * (par + 8), pb + UP * (par + 8), 44.0, 30.0, one(rng, K.SHIP_TIMBER), rng=rng)
    fz = TZ - DHW + 14
    for sx in (-1, 1):                                             # the open rail at the front, where the ladder comes up
        for x in (TX + sx * (DHW - 14), TX + sx * 170.0):
            beam((x, fz, DK - 10), (x, fz, DK + 185), 28.0, 28.0, one(rng, K.RIB), up=np.array([1.0, 0, 0]), rng=rng)
            K.whitewash_dab(mb, rng, (x, fz - 15.0, DK + 170.0), (0.0, -1.0, 0.0), 26.0)
        xa, xb = sorted((TX + sx * (DHW - 14), TX + sx * 170.0))      # the bulwark cut down either side of the ladder's head: its stripe faces us
        K.hull_planks(mb, rng, np.array([xa, fz - 16.0, DK - 6.0]), np.array([1.0, 0.0, 0.0]), UP, xb - xa, 196.0, upright=True, plank=58.0, stripe="line",
                      stripe_at=0.66, stripe_w=30.0, rivets=None, thick=8.0, colours=pink, bare=0.0)
        beam((xa - 14, fz - 16, DK + 198), (xb + 14, fz - 16, DK + 198), 36.0, 22.0, one(rng, K.SHIP_TIMBER), rng=rng)
    # on the deck: the lookout's chest, a stool, a horn on the right front post, an iron lantern
    A.box(mb("paint"), (TX - 215, TZ + 190, DK + 55), (130.0, 90.0, 110.0), one(rng, K.HULL_PINK))
    A.box(mb("metal"), (TX - 215, TZ + 190, DK + 114), (138.0, 98.0, 10.0), one(rng, K.IRON))
    K.horn_on_peg(mb, rng, (TX + DHW + 16.0, fz + 10.0, DK + 120.0), (0.0, -1.0), length=125.0)
    K.iron_lantern(mb, rng, (TX + 215.0, TZ - 150.0, DK), size=52.0)
    # the pole at the deck's back-left corner: THE red swallowtail at its head, a hoist of three code flags under it
    fp = np.array([TX - DHW + 26, TZ + DHW - 26, DK - 20.0])
    top = fp + UP * 580.0
    B.tube(wood, [fp, top], [15, 10], one(rng, K.SPAR), sides=6, rng=rng)
    B.lathe(mb("metal"), [(4, 0), (13, 8), (9, 22), (2, 32)], tuple(top), one(rng, K.BRASS), segs=6, close_top=True)
    flag(rng, top - UP * 46.0, 400.0, 78.0, red_cloth(), tail=0.3, droop=0.12)
    B.tube(mb("rope"), [top - UP * 20, fp + UP * 250], 2.6, one(rng, K.TAR), sides=3, cap=False)
    if ARGS["yard"] > 0:
        # the stronger pass: the pole stands 5 game pixels inside the mirror's rim on the canvas (the long lens: no place
        # on the deck is far enough left), so the hoist hung from the pole lay half behind the rim and the yoke's post.
        # A short signal yard across the pole under the pennant carries it out over the deck's left side, clear of both
        yr = top - UP * 120.0
        ye = yr - np.array([1.0, 0.0, 0.0]) * ARGS["yard"]
        B.tube(wood, [yr + np.array([40.0, 0.0, 0.0]), ye], [8, 6], one(rng, K.SPAR), sides=6, rng=rng)
        B.tube(mb("rope"), [ye, fp + UP * 250], 2.6, one(rng, K.TAR), sides=3, cap=False)            # the halyard down to its cleat
        for j, cn in enumerate(("blue", "yellow", "white")):
            flag(rng, ye - UP * (30.0 + j * 84.0), 104.0, 72.0, code(cn), droop=0.1)
        where("the signal yard's end", ye)
    else:
        for j, cn in enumerate(("blue", "yellow", "white")):
            flag(rng, top - UP * (140.0 + j * 88.0), 104.0, 76.0, code(cn), droop=0.1)
    where("the pole's head", top)


def build_ladder():
    rng = np.random.default_rng(31713210)
    lx, lz0 = PM.LADDER_FOOT
    lz1, ltop = TZ - DHW - 12.0, DK + 165.0
    zt = lz0 + (lz1 - lz0) * (ltop - F) / (DK - F)
    for s in (-1, 1):
        beam((lx + s * 126, lz0, F - 20), (lx + s * 126, zt, ltop), 26.0, 30.0, one(rng, K.SPAR), up=np.array([1.0, 0, 0]), rng=rng)
        K.whitewash_dab(mb, rng, (lx + s * 126, lz0 - 16.0, F + 60.0), (0.0, -1.0, 0.0), 30.0)
    for hh in np.arange(F + 78.0, DK + 10, 78.0):
        zz = lz0 + (lz1 - lz0) * (hh - F) / (DK - F)
        beam((lx - 126, zz, hh), (lx + 126, zz, hh), 18.0, 16.0, one(rng, K.HAND_WORN if (hh - F) < 560 else K.SPAR), rng=rng)


# --------------------------------------------------------------------------- the mirror (front piece 10)
MC = np.array([TX, TZ + 30.0, DK + 370.0])
R_GLASS, R_OUT = 178.0, 205.0
AIM = K.unit(np.array([0.35, -0.94, 0.0]))                       # back at the monastery: at the camera, a little to its right
MU = np.cross(UP, AIM)                                            # the trunnions' axis
YK = R_OUT + 40.0


def mirror_frame():
    tilt = math.radians(8.0 + ARGS["tilt"])
    mn = AIM * math.cos(tilt) + UP * math.sin(tilt)
    return mn, np.cross(mn, MU)


def build_yoke():
    """The turntable and the timber yoke: the plate's (they do not tip)."""
    rng = np.random.default_rng(31713220)
    B.lathe(mb("wood"), [(118, 0), (118, 34), (96, 40)], (MC[0], MC[1], DK), one(rng, K.RIB), segs=18, close_top=True)
    B.lathe(mb("metal"), [(122, 0), (122, 12)], (MC[0], MC[1], DK + 12), one(rng, K.IRON), segs=18, close_top=False)
    beam(MC - MU * (YK + 22) - UP * (370 - 66), MC + MU * (YK + 22) - UP * (370 - 66), 50.0, 56.0, one(rng, K.RIB), rng=rng)
    for s in (-1, 1):
        b_ = MC + MU * s * YK
        beam(b_ - UP * 330, b_ + UP * 52, 44.0, 46.0, one(rng, K.RIB), up=AIM, rng=rng)
        beam(b_ - UP * 300 - MU * s * 20, b_ - UP * 150 - MU * s * 0 + AIM * 0, 20.0, 24.0, one(rng, K.SHIP_TIMBER), rng=rng)
        A.box(mb("metal"), b_ + UP * 48, (60.0, 60.0, 16.0), one(rng, K.IRON), R=np.stack([MU, AIM, UP], -1))
        bolt(b_ - UP * 250 - AIM * 26, 6.5)
        bolt(b_ - UP * 120 - AIM * 26, 6.5)


def build_mirror():
    """Everything that tips: the disc of polished plating in its iron-bound rim, the trunnions, the toothed quadrant."""
    rng = np.random.default_rng(31713221)
    mn, mv = mirror_frame()
    th = np.linspace(0, 2 * math.pi, 41)[:-1]
    rim = MC + (np.cos(th)[:, None] * MU + np.sin(th)[:, None] * mv) * R_OUT
    mb("wood", P10).add(np.vstack([rim - mn * 40, rim, [MC - mn * 40]]), one(rng, K.RIB),
                        quads=[(k, (k + 1) % 40, 40 + (k + 1) % 40, 40 + k) for k in range(40)], tris=[((k + 1) % 40, k, 80) for k in range(40)])
    ring = MC + mn * 4 + (np.cos(th)[:, None] * MU + np.sin(th)[:, None] * mv) * (R_OUT - 12)
    B.tube(mb("metal", P10), np.vstack([ring, ring[:1]]), 15.0, one(rng, K.IRON), sides=6, cap=False)
    for a in np.linspace(0, 2 * math.pi, 13)[:-1]:               # the rim's bolts
        bolt(MC + mn * 16 + (math.cos(a + 0.2) * MU + math.sin(a + 0.2) * mv) * (R_OUT - 12), 6.0, P10, "#5a5c64")
    # the glass: polished ship's plating. It GLOWS: the sun thrown back in its upper part, pale sky in its lower half,
    # dents (the metal is beaten, not cast) and one patch riveted on
    rr = np.linspace(0, 1, 15)[:, None]
    aa = np.linspace(0, 2 * math.pi, 49)[None, :]
    U, Vv = rr * np.cos(aa), rr * np.sin(aa)
    P = MC[None, None] + mn * 7 + (U[..., None] * MU + Vv[..., None] * mv) * R_GLASS
    sky = K.lerp(hexc("#9fb4d4"), hexc("#dbe4f1"), sm((Vv + 1.0) / 1.3)[..., None]) * 1.05
    hot = np.exp(-(((U - 0.12) ** 2 + (Vv - 0.34) ** 2) / 0.17))[..., None]
    dent = (B.fbm(U * 4.2 + 3, Vv * 4.2, 2, 5) - 0.5)[..., None]
    c = sky * (1 + 0.22 * dent)
    c = K.lerp(c, np.array([1.0, 0.965, 0.86]) * ARGS["hot"], np.clip(hot * 1.25 * (1 + 0.5 * dent), 0, 1))
    patch = ((U > -0.62) & (U < -0.22) & (Vv > -0.68) & (Vv < -0.36))[..., None]
    c = np.where(patch, c * 0.8 + hexc("#8a94a6") * 0.12, c)
    K.quad_grid(mb("pane", P10), P, c)
    for pu, pv in ((-0.62, -0.68), (-0.42, -0.68), (-0.22, -0.68), (-0.62, -0.52), (-0.22, -0.52), (-0.62, -0.36), (-0.42, -0.36), (-0.22, -0.36)):
        bolt(MC + mn * 9 + (pu * MU + pv * mv) * R_GLASS, 4.5, P10, "#4a4c55")
    for s in (-1, 1):
        B.tube(mb("metal", P10), [MC + MU * s * (R_OUT - 8), MC + MU * s * (YK + 54)], 17.0, one(rng, K.IRON), sides=8)
    # the toothed quadrant outside the right trunnion: the chains pull its two ends
    qc = MC + MU * (YK + 46)
    qr = 165.0
    arc = [qc + qr * (math.cos(a) * mn + math.sin(a) * mv) for a in np.linspace(math.radians(195), math.radians(345), 14)]
    B.tube(mb("metal", P10), arc, 11.0, one(rng, K.IRON), sides=6)
    for p in arc[1:-1]:
        B.tube(mb("metal", P10), [p, p + (p - qc) / qr * 20], 5.5, one(rng, K.IRON), sides=4)
    for p in (arc[0], arc[-1], arc[len(arc) // 2]):
        beam(qc, p, 12.0, 18.0, one(rng, K.IRON), "metal", P10, up=MU)
    return arc[-1], arc[0]


# --------------------------------------------------------------------------- the crank
def build_crank(q_front, q_back):
    rng = np.random.default_rng(31713230)
    cx, cz = PM.CRANK
    ch = F + 340.0
    for zz in (cz + 50.0, cz + 210.0):                           # two trestles
        for s in (-1, 1):
            beam((cx + s * 124, zz, F - 20), (cx + s * 20, zz, ch + 40), 46.0, 46.0, one(rng, K.RIB), up=np.array([0.0, 1.0, 0.0]), rng=rng)
        A.box(mb("wood"), (cx, zz, ch + 46), (104.0, 58.0, 46.0), one(rng, K.RIB))
        beam((cx - 96, zz - 2, F + 90), (cx + 96, zz - 2, F + 90), 20.0, 34.0, one(rng, K.SHIP_TIMBER), rng=rng)
    B.tube(mb("metal"), [(cx, cz - 46, ch), (cx, cz + 250, ch)], 19.0, one(rng, K.IRON), sides=8)
    B.tube(mb("wood"), [(cx, cz + 80, ch), (cx, cz + 180, ch)], 68.0, one(rng, K.SHIP_TIMBER), sides=14)
    for zz in np.linspace(cz + 88, cz + 172, 5):
        th = np.linspace(0, 2 * math.pi, 17)
        B.tube(mb("metal"), np.stack([cx + 72 * np.cos(th), np.full(17, zz), ch + 72 * np.sin(th)], -1), 6.0, hexc("#2c2d33"), sides=4, cap=False)
    wr = 142.0
    wc = np.array([cx, cz - 22.0, ch])
    th = np.linspace(0, 2 * math.pi, 33)
    rimc = one(rng, K.SHIP_TIMBER)
    B.tube(mb("wood"), np.stack([wc[0] + wr * np.cos(th), np.full(33, wc[1]), wc[2] + wr * np.sin(th)], -1), 15.0, rimc, sides=6, cap=False)
    B.tube(mb("metal"), np.stack([wc[0] + wr * np.cos(th), np.full(33, wc[1] - 9), wc[2] + wr * np.sin(th)], -1), 5.0, one(rng, K.BRASS), sides=4, cap=False)
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        d = np.array([math.cos(a), 0.0, math.sin(a)])
        B.tube(mb("wood"), [wc + d * 30, wc + d * wr], 9.5, one(rng, K.HAND_WORN), sides=5)                       # a spoke, worn pale
        B.tube(mb("wood"), [wc + d * (wr + 8), wc + d * (wr + 36), wc + d * (wr + 54)], [10, 13.5, 9], one(rng, K.HAND_WORN), sides=6)
        B.blobs(mb("whitewash"), [wc + d * (wr + 56)], (12.0, 12.0, 12.0), one(rng, K.WHITEWASH, 0.02), rng, lump=0.1)     # its end dabbed white
    B.tube(mb("metal"), [wc - np.array([0, 30.0, 0]), wc + np.array([0, 22.0, 0])], 34.0, one(rng, K.BRASS), sides=10)
    # the chains: off the drum, up past the front-right leg through a sheave under the deck's corner, to the quadrant
    sheave = np.array([TX + THW + 46.0, TZ - THW - 46.0, DK - 150.0])
    A.box(mb("wood"), sheave - UP * 30, (48.0, 74.0, 96.0), one(rng, K.RIB))
    beam(sheave + UP * 20, np.array([TX + THW, TZ - THW, DK - 60.0]), 26.0, 30.0, one(rng, K.RIB), rng=rng)
    th = np.linspace(0, 2 * math.pi, 13)
    B.tube(mb("metal"), np.stack([sheave[0] + 36 * np.cos(th), np.full(13, sheave[1] - 40), sheave[2] + 36 * np.sin(th)], -1), 8.0, one(rng, K.IRON), sides=4, cap=False)
    for dx, q in ((-14.0, q_front), (14.0, q_back)):
        a = np.array([cx + dx, cz + 130.0, ch + 72.0])
        b = sheave + np.array([dx * 0.6, -40.0, 30.0])
        t = np.linspace(0, 1, 9)[:, None]
        run = a + (b - a) * t - UP * (26.0 * np.sin(np.pi * t))
        B.tube(mb("metal"), run, 6.5, hexc("#2c2d33"), sides=4)
        if ARGS["mirror"] > 0:
            B.tube(mb("metal"), [b, q], 6.5, hexc("#2c2d33"), sides=4)
        else:
            B.tube(mb("metal"), [b, b + (q - b) * 0.55], 6.5, hexc("#2c2d33"), sides=4)
    where("the wheel's hub", wc)


# --------------------------------------------------------------------------- the signal mast and the flag locker
def build_mast():
    rng = np.random.default_rng(31713240)
    mx, mz = PM.MAST
    top, yard = F + 1240.0, F + 950.0
    B.tube(mb("wood"), [(mx, mz, F - 40), (mx, mz, top)], [30, 18], one(rng, K.SPAR), sides=8, rng=rng)
    B.lathe(mb("metal"), [(6, 0), (22, 10), (15, 30), (3, 44)], (mx, mz, top), one(rng, K.BRASS), segs=6, close_top=True)
    for a in np.linspace(0, 2 * math.pi, 8)[:-1]:               # the stone socket: a ring of squared stones, wedged
        A.box(mb("dressed"), (mx + 78 * math.cos(a), mz + 78 * math.sin(a), F + 26.0), (74.0, 52.0, 78.0), one(rng, K.DRY_STONE, 0.06),
              R=np.array([[math.cos(a + 1.571), -math.sin(a + 1.571), 0], [math.sin(a + 1.571), math.cos(a + 1.571), 0], [0, 0, 1]]))
    K.whitewash_band(mb, rng, (mx, mz, F + 66.0), 27.0, 110.0)
    ya, yb = np.array([mx - 400.0, mz, yard]), np.array([mx + 120.0, mz, yard])
    beam(ya, yb, 22.0, 26.0, one(rng, K.SPAR), rng=rng)
    for xe in (ya, yb):
        B.tube(mb("rope"), [(mx, mz, top - 50), xe + UP * 10], 3.0, one(rng, K.TAR), sides=3, cap=False)
    for (gx, gz) in ((mx - 150, mz - 250), (mx + 250, mz + 380), (mx - 110, mz + 400)):                    # the stays
        K.tarred_rope(mb, rng, (mx, mz, top - 120), (gx, gz, F + 34), sag=0.015, r=3.6)
        A.box(mb("wood"), (gx, gz, F + 12), (24.0, 24.0, 60.0), one(rng, K.RIB))
    for dx, flags in ((30.0, (("red", "white"), ("yellow", None), ("blue", "yellow"), ("white", "red"))), (215.0, (("blue", None), ("yellow", "blue"), ("white", None)))):
        hp = ya + np.array([dx, 0, 0])
        B.tube(mb("rope"), [hp, hp - UP * (118 + len(flags) * 104)], 2.8, one(rng, K.TAR), sides=3, cap=False)
        B.tube(mb("rope"), [hp - UP * (118 + len(flags) * 104), (mx + (dx - 400) * 0.12, mz, F + 230)], 2.8, one(rng, K.TAR), sides=3, cap=False)
        for j, (c0, c1) in enumerate(flags):
            flag(rng, hp - UP * (112 + j * 104), 122.0, 90.0, code(c0), None if c1 is None else code(c1), droop=0.08)
    where("the mast's head", (mx, mz, top))
    # the flag locker: pigeonholes facing us, a rolled flag's end in each
    lx, lz = LOCKER
    A.box(mb("paint"), (lx, lz, F + 120.0), (210.0, 110.0, 250.0), one(rng, K.HULL_PINK))
    A.box(mb("wood"), (lx, lz, F + 252.0), (228.0, 128.0, 18.0), one(rng, K.SILVER))
    names = ("red", "yellow", "white", "blue")
    for r_ in range(3):
        for c_ in range(4):
            hx, hh = lx - 76 + c_ * 51, F + 46 + r_ * 72
            A.box(mb("dark"), (hx, lz - 54, hh + 6), (42.0, 6.0, 56.0), hexc("#221f22"))
            nm = names[(r_ + c_ * 3) % 4]
            cc = hexc(K.ALX_RED) * 0.9 if nm == "red" else CODE[nm] * 0.8
            B.tube(mb("cloth"), [(hx, lz - 62, hh - 8), (hx, lz - 30, hh - 8)], 14.0, cc, sides=7)
    for k in range(3):
        K.whitewash_dab(mb, rng, (lx - 105 + 105 * k, lz - 56, F + 246.0), (0.0, -1.0, 0.0), 22.0)


# --------------------------------------------------------------------------- the log desk
DESK_LOW = 80.0


def build_desk():
    rng = np.random.default_rng(31713250)
    dx, dz = DESK
    A.box(mb("wood"), (dx, dz + 30, F + 130.0), (74.0, 74.0, 280.0), one(rng, K.RIB))
    sl = math.radians(52.0)
    du, dv = np.array([1.0, 0.0, 0.0]), np.array([0.0, math.cos(sl), math.sin(sl)])
    dn = np.cross(du, dv)                                          # toward the viewer and up
    # (the scale pass: the board's middle was 390 up, a person's eye, its top 488; a reader looks down on
    # it now; and its post stopped 80 short of the board behind it, and meets it)
    o = np.array([dx, dz - 10.0, F + 390.0 - DESK_LOW])
    prism(mb("wood"), [(-175, -125), (175, -125), (175, 125), (-175, 125)], o, du, dv, dn, -26, 0, one(rng, K.SHIP_TIMBER))
    prism(mb("wood"), [(-175, -137), (175, -137), (175, -121), (-175, -121)], o, du, dv, dn, 0, 22, one(rng, K.RIB))          # its lip
    for s in (-1, 1):                                              # the book, open: two pages, ruled columns, lines of her hand
        x0, x1 = (4, 150) if s > 0 else (-150, -4)
        prism(mb("cloth"), [(x0, -104), (x1, -104), (x1, 108), (x0, 108)], o, du, dv, dn, 0, 12, hexc(K.PAPER) * 1.05)
        for cx_ in (x0 + 40, x0 + 78):
            prism(mb("cloth"), [(cx_, -96), (cx_ + 3.5, -96), (cx_ + 3.5, 100), (cx_, 100)], o, du, dv, dn, 12, 13.5, hexc("#7a6f66"))
        rows = 9 if s < 0 else 5                                   # the right page is not full yet
        for k in range(rows):
            v = 84 - k * 21
            for (a0, a1) in ((x0 + 8, x0 + 34), (x0 + 46, x0 + 72), (x0 + 86, x0 + 86 + rng.uniform(22, 52))):
                prism(mb("cloth"), [(a0, v), (a1, v), (a1, v + 8), (a0, v + 8)], o, du, dv, dn, 12, 13.5, hexc("#4a4038"))
    A.box(mb("metal"), o + du * 160 + dv * 100 + dn * 18, (30.0, 30.0, 30.0), hexc("#26252a"))                               # the ink pot
    # the hood: two posts behind, a pent roof of hull planks out over the desk, a shuttered lantern hung under it
    for s in (-1, 1):
        beam((dx + s * 205, dz + 190, F - 20), (dx + s * 205, dz + 190, F + 840), 44.0, 50.0, one(rng, K.RIB), up=np.array([1.0, 0, 0]), rng=rng)
        beam((dx + s * 205, dz + 190, F + 800), (dx + s * 205, dz - 150, F + 742), 30.0, 34.0, one(rng, K.SHIP_TIMBER), rng=rng)
    a0 = np.array([dx - 245.0, dz - 190.0, F + 735.0])
    run = np.array([0.0, 420.0, 72.0])
    K.hull_planks(mb, rng, a0, np.array([1.0, 0.0, 0.0]), run / np.linalg.norm(run), 490.0, float(np.linalg.norm(run)), upright=True, plank=98.0, stripe="wander",
                  rivets=None, thick=12.0, bare=0.3)
    A.box(mb("wood"), (dx, dz - 196, F + 726), (500.0, 16.0, 30.0), one(rng, K.SILVER))
    K.iron_lantern(mb, rng, (dx - 150.0, dz - 150.0, F + 560.0), size=50.0, hang=(dx - 150.0, dz - 150.0, F + 735.0))
    # the chest of filled logs beside it, its lid back: the books' backs in a row
    cx_, cz_ = dx + 330.0, dz + 20.0
    A.box(mb("paint"), (cx_, cz_, F + 70.0), (230.0, 150.0, 150.0), one(rng, K.HULL_PINK))
    for ddx in (-84, 84):
        A.box(mb("metal"), (cx_ + ddx, cz_, F + 70), (18.0, 158.0, 156.0), one(rng, K.IRON))
    A.box(mb("paint"), (cx_, cz_ + 86, F + 236.0), (230.0, 16.0, 150.0), one(rng, K.HULL_PINK) * 0.9)
    for k in range(8):
        A.box(mb("cloth"), (cx_ - 91 + k * 26, cz_ - 10, F + 160.0), (21.0, 110.0, 34.0 + 10 * (k % 3)), one(rng, K.BOOK_COVERS, 0.08))
    where("the book", o)


# --------------------------------------------------------------------------- the brazier's smoke
SMOKE_TIERS = ("smoke", "smoke_mid", "smoke_far")     # its three thinnings: one material each, none casts a shadow
PLUME = []                                            # its lumps [(middle, radius)], for build_plants


def behind_smoke(pts, h):
    """Which of these ground places (x, n) have a plant ``h`` tall whose head the camera sees THROUGH the plume's thicker
    lumps (the stronger pass: a thistle head or a stone seen through the smoke's thick third (0.6) read in the game as small
    grey stones in it). Projected: inside a lump's disc on the canvas (its radius grown by 2 game pixels) and behind it."""
    if not PLUME or ARGS["clear_smoke"] <= 0 or not len(pts):
        return np.zeros(len(pts), bool)
    p = np.asarray(pts, float)[:, :2]
    out = np.zeros(len(p), bool)
    for hh in (0.0, 0.5 * h, h):
        rel = np.column_stack([p, np.full(len(p), F + hh)]) - CPOS
        t = rel @ CFW
        cc, rr = PROJ * (rel @ CRT) / t, -PROJ * KK * (rel @ CVT) / t
        for m, rad in PLUME:
            mr = m - CPOS
            tm = mr @ CFW
            mc, mrow = PROJ * (mr @ CRT) / tm, -PROJ * KK * (mr @ CVT) / tm
            out |= (np.hypot(cc - mc, (rr - mrow) / KK) < PROJ * rad / tm + 2.0 * ARGS["clear_smoke"]) & (t > tm)
    return out


def plume(at):
    """Lotte's brazier's smoke, the room's own (the kit's dark lumps in a row, made longer and thicker, read in the game
    as a grey log lying from the wheel to the deck's corner): pale lumps spaced unevenly, scattering wider
    as they drift downwind (the wind's way, left and away), thinning in three steps and greying into the Mist; a few
    of the far ones dropped so the plume breaks up before it ends."""
    rng = np.random.default_rng(31713265)
    n, length, size = 22, ARGS["smoke"], 44.0
    f = np.sort(np.clip((np.arange(n) + rng.uniform(0.1, 0.9, n)) / n, 0.02, 1.0))
    keep = (f < 0.45) | (rng.uniform(0, 1, n) > 0.3)                                  # the broken tail
    P = (at + WIND * (length * f ** 1.15)[:, None] + UP * (length * ARGS["smoke_rise"] * f ** 0.5)[:, None]
         + SIDE * (rng.normal(0, 1, n) * size * (0.3 + 2.0 * f))[:, None] + UP * (rng.normal(0, 1, n) * size * 0.5 * f)[:, None])
    r = size * (0.7 + 2.8 * f) * rng.uniform(0.8, 1.2, n)
    near, far = hexc("#c2bec0"), hexc("#d6d3dc")
    PLUME[:] = [(P[k], r[k] * 1.25) for k in np.flatnonzero(keep & (f < 0.34))]      # the thick third, at the brazier (build_plants reads them)
    for k in np.flatnonzero(keep):
        c = K.lerp(near, far, min(1.0, f[k] * 1.3))
        tier = SMOKE_TIERS[min(2, int(f[k] * 3.0))]
        B.blobs(mb(tier), [P[k]], (r[k] * 1.25, r[k] * 1.1, r[k] * 0.95), c, rng, lump=0.1, rings=12, segs=18)


# --------------------------------------------------------------------------- Lotte's lean-to, the brazier
LEAN_UP = 130.0                     # the scale pass: its eave was 491 over the ground, under a hat (a person is 530); 621 now


def leanto_frame(mb, rng, rise):
    """The lean-to's posts, roof and back wall, ``rise`` higher than they were first drawn."""
    x0, x1, n0, n1 = LEAN
    for (x, n, h) in ((x0, n0, 520.0), (x1, n0, 520.0), (x0, n1, 650.0), (x1, n1, 650.0)):
        beam((x, n, F - 20), (x, n, F + h + rise), 42.0, 46.0, one(rng, K.RIB), up=np.array([1.0, 0, 0]), rng=rng, to=mb)
    run = np.array([0.0, n1 - n0 + 130.0, 150.0])
    K.hull_planks(mb, rng, np.array([x0 - 46.0, n0 - 76.0, F + 512.0 + rise]), np.array([1.0, 0.0, 0.0]), run / np.linalg.norm(run), x1 - x0 + 92.0, float(np.linalg.norm(run)),
                  upright=True, plank=104.0, stripe="wander", rivets=None, thick=12.0, bare=0.3)
    A.box(mb("wood"), ((x0 + x1) / 2, n0 - 80, F + 505 + rise), (x1 - x0 + 100.0, 16.0, 28.0), one(rng, K.SILVER))
    K.hull_planks(mb, rng, np.array([x0, n1 + 8.0, F - 10.0]), np.array([1.0, 0.0, 0.0]), UP, x1 - x0, 640.0 + rise, upright=True, plank=104.0, stripe="wander", rivets=None,
                  thick=12.0, bare=0.25)


def build_leanto():
    rng = np.random.default_rng(31713260)
    x0, x1, n0, n1 = LEAN
    K._again(mb, rng, leanto_frame, 0.0, new=(LEAN_UP,))
    K.bedroll(mb, rng, ((x0 + x1) / 2 + 40, n1 - 120, F), length=260.0, r=44.0, yaw=0.0)
    A.barrel(B, mb, rng, (x0 - 90.0, n1 - 60.0, F), r=62.0, h=150.0, colours=K.SHIP_TIMBER + K.SILVER)
    for k in range(5):                                             # firewood under the roof
        B.tube(mb("wood"), [(x1 - 150 + k * 24, n1 - 330, F + 22 + (k % 2) * 30), (x1 - 150 + k * 24, n1 - 130, F + 22 + (k % 2) * 30)], 17.0,
               one(rng, K.SHIP_TIMBER, 0.08), sides=6)
    at = BRAZIER + (F,)                                           # Lotte's brazier, by where she stands her watch: its smoke goes left and away
    fire = K.brazier(mb, rng, at, h=150.0, r=58.0, lit=False)
    plume(np.asarray(fire, float) + UP * 20)
    K.whitewash_dab(mb, rng, (x0, n0 - 24.0, F + 500.0 + LEAN_UP), (0.0, -1.0, 0.0), 30.0)


# --------------------------------------------------------------------------- thistles, tufts, stones
def build_plants():
    rng = np.random.default_rng(31713270)
    cx, cz = PM.CRANK
    clear = [(TX - 190, -700, TX + 190, TZ - 100),                               # the ladder
             (cx - 230, cz - 120, cx + 230, cz + 330), (DESK[0] - 290, DESK[1] - 300, DESK[0] + 480, DESK[1] + 260),
             (LEAN[0] - 190, LEAN[2] - 200, LEAN[1] + 60, LEAN[3] + 40), (LOCKER[0] - 130, LOCKER[1] - 120, LOCKER[0] + 130, LOCKER[1] + 80), (BRAZIER[0] - 110, BRAZIER[1] - 150, BRAZIER[0] + 110, BRAZIER[1] + 90),
             (PM.MAST[0] - 110, PM.MAST[1] - 110, PM.MAST[0] + 110, PM.MAST[1] + 110)]
    land = [tuple(p) for p in FACES["front"].line] + BACK

    def ok(x, n):
        return PL._inside_poly(np.array([x]), np.array([n]), land)[0] and not any(a <= x <= c and b <= n <= d for a, b, c, d in clear)
    th, tf, rb = [], [], []
    for _ in range(900):
        x, n = rng.uniform(-1230, 2600), rng.uniform(-600, 1300)
        near = n < -330 or np.hypot(x - TX, n - TZ) < 620 or K.path_dist(np.array(x), np.array(n), BACK) < 170
        if not ok(x, n) or rng.uniform() > (0.8 if near else 0.14):
            continue
        d_lip = float(K.path_dist(np.array(x), np.array(n), LIP))
        if d_lip < 70:
            continue
        (th if rng.uniform() < 0.62 else tf).append((x, n, F))
    for p in BACK[2:]:
        for _ in range(3):
            rb.append((p[0] + rng.uniform(-260, 260), p[1] - rng.uniform(30, 150), F - 6.0))
    n0 = len(th) + len(rb)
    th = [q for q, b in zip(th, behind_smoke(th, 250.0)) if not b]
    rb = [q for q, b in zip(rb, behind_smoke(rb, 120.0)) if not b]
    print(f"plants: {n0 - len(th) - len(rb)} thistles and stones seen through the smoke left out")
    K.thistles(mb, rng, th, size=(150.0, 250.0), wind=WIND)
    K.tufts(mb, rng, tf, size=(45.0, 95.0), wind=WIND)
    K.rubble(mb, rng, rb, size=(40.0, 120.0))
    K.rubble(mb, rng, [(x, n, z - 4.0) for x, n, z in tf[::7]], size=(22.0, 50.0))
    # the tip's own edge and the lip left of the mast: tufts in the kerb's gaps, low
    K.tufts(mb, rng, [(-1195.0 + rng.uniform(-10, 14), n, F) for n in np.arange(-1350.0, -150.0, 170.0)], size=(30.0, 60.0), wind=WIND)
    print(f"plants: {len(th)} thistles, {len(tf)} tufts")


# --------------------------------------------------------------------------- the Mist and the sky
PINNACLES = [((1506.0, 22050.0), 2300.0, 480.0, 0.74), ((5650.0, 33050.0), 900.0, 380.0, 0.84)]     # (x, n), height over the sea, radius, far
FARD = 190000.0                     # the camera sees 200,000 and no further (the Stage clips there)


def build_sea():
    """THE MIST AS THIS CAMERA SEES IT: 18,000 to 60,000 off in the window, at 6 to 19 degrees. A level floor of cloud
    with its swells PAINTED, and painted in the camera's own frame: a swell is so many game pixels long and its band so
    much of the distance deep (the noise runs on the canvas column and the logarithm of the distance), so the bands are
    long across the picture and thinner the further off, as a cloud sea's are, and none is a puff with an outline (the
    Bell Loft: edge-on, a puff is a crescent, and rows of them are dunes). Troughs a little toward the deep Mist, crests
    a little toward its sunlit top; paler with distance, into the horizon's haze well above the window."""
    seed = 713
    cols = np.arange(-64.0, GW + 66.0, 2.0)
    rows = np.arange(GH + 3.0, 127.0, -0.5)
    d0 = ray(np.zeros(1), rows)[:, 2]
    t = (SEA - CPOS[2]) / d0
    keep = (d0 < 0) & (t < FARD)
    rows, t = rows[keep], t[keep]
    Cc, Rr = np.meshgrid(cols, rows)
    T = np.broadcast_to(t[:, None], Cc.shape)
    P = CPOS[None, None] + ray(Cc, Rr) * T[..., None]
    w = np.log(T)
    slant = Cc + 520.0 * (w - 10.0)
    a = B.fbm(slant / 84.0 + 3.0, w / 0.062 + seed, 3, seed)
    b = B.fbm(slant / 38.0 + 9.0, w / 0.027, 2, seed + 3)
    c = B.fbm(Cc / 230.0 + 1.0, w / 0.21 + 5, 2, seed + 5)
    tone = np.clip(3.3 * (0.54 * a + 0.24 * b + 0.22 * c - 0.5) + 0.1, -1, 1) * ARGS["swell"]
    tone = tone * (1.0 - 0.55 * sm((T - 30000.0) / 60000.0))
    calm = np.zeros(Cc.shape)
    for (px, pn), _h, pr, _f in PINNACLES:
        calm = np.maximum(calm, sm(np.clip(1 - (np.hypot(P[..., 0] - px, P[..., 1] - pn) - 1.5 * pr) / (4.0 * pr), 0, 1)))
    if ARGS["saw"] > 0:
        # the stronger pass: each swell a BAND lit toward its crest, its near foot in the trough's shade, the next one's
        # crest standing out against it (with the sun behind the viewer the lit faces are the ones we see). The bands
        # follow the log of the distance, so they thin going off; they wave and break along the columns
        warp = 2.4 * (B.fbm(slant / 240.0 + 2.0, w / 0.3 + 7, 2, seed + 11) - 0.5) + 1.2 * (c - 0.5)
        ph = w / ARGS["band"] + warp
        # (the scale pass: the bands came at one pitch, a row of even stripes behind the tower. Their spacing is uneven now,
        # from two thirds of the pitch to twice it)
        ph = ph + ARGS["uneven"] * (0.16 * np.sin(2 * math.pi * ph / 2.7 + 0.6) + 0.13 * np.sin(2 * math.pi * ph / 4.3 + 2.0))
        s = ph - np.floor(ph)
        saw = 2.0 * s ** 1.6 - 1.0
        amp = 0.15 + 0.85 * sm(np.clip((B.fbm(slant / 120.0 + 5.0, np.floor(ph) * 0.37, 2, seed + 13) - 0.32) / 0.3, 0, 1))
        tone = K.lerp(tone, saw * amp, ARGS["saw"]) * (1.0 - 0.45 * sm((T - 30000.0) / 60000.0))
    tone = (tone * (1 - calm))[..., None]
    C = np.where(tone < 0, K.lerp(K.col("mist"), K.col("mist_deep"), ARGS["trough"] * -tone), K.lerp(K.col("mist"), K.col("mist_top"), ARGS["crest"] * tone))
    f = np.clip((T - 24000.0) / (95000.0 - 24000.0), 0, 1)[..., None] ** 0.8
    C = K.lerp(C, hexc("#cfd0e2"), ARGS["pale"] * f)
    g = sm((T - 95000.0) / (FARD - 95000.0))[..., None]
    C = K.lerp(C, HORIZON, g) * MIST_VALUE
    K.quad_grid(mb("mist"), P, C)
    # the sky above it, never in the window: the horizon's haze going up into a pale blue, cumulus with lavender undersides
    rows = np.arange(float(rows.min()) + 0.5, -8.0, -1.0)
    Cc, Rr = np.meshgrid(cols, rows)
    P = CPOS[None, None] + ray(Cc, Rr) * (FARD * 1.002)
    up = np.clip((127.0 - Rr) / 127.0, 0, 1)[..., None]
    C = K.lerp(HORIZON / ARGS["sky"], K.lerp(hexc("#c6d8e6"), hexc("#8fb0d6"), up ** 0.8), sm(up / 0.3))
    n1 = B.fbm(Cc / 60.0 + 4, Rr / 15.0, 4, seed + 9)
    n2 = B.fbm(Cc / 60.0 + 4, (Rr + 5.0) / 15.0, 4, seed + 9)
    cl = (sm((n1 - 0.52) / 0.13) * sm((Rr - 4.0) / 16.0) * sm((116.0 - Rr) / 24.0))[..., None]
    under = np.clip((n2 - n1) * 6.0 + 0.45, 0, 1)[..., None]
    C = K.lerp(C, K.lerp(hexc("#f1eff4"), hexc("#b4b1cc"), under), cl * 0.92)
    K.quad_grid(mb("mist"), P, C * ARGS["sky"] * MIST_VALUE)


HORIZON = hexc("#cdd3e4")


def build_pinnacles():
    rng = np.random.default_rng(31713280)
    # (the third polish: ledges 0.65 and crown 0.9 drew the near one in the game as a plain stepped tooth, flat-topped.
    # Now more of its taper in ledges and its top broken deeper, --pin_ledges/--pin_crown. Its far was tried at 0.8 and
    # 0.88 and kept at 0.74: in this grade far rock is no paler, the tone moved by 3 levels either way)
    for (x, n), top, r, far in PINNACLES:
        K.pinnacle(mb, rng, (x, n, MIST - 400.0), SEA + top, r, taper=0.5, sides=5, far=far, mist=K.mist_fade(MIST, SWELL, over=900.0),
                   lean=(rng.uniform(-60, 120), 0.0), segs=40, vapour=False, ledges=ARGS["pin_ledges"], crown=ARGS["pin_crown"], beds=0.7)
        where("a pinnacle's head", (x, n, SEA + top))


def flare_specs():
    """THE MIRROR'S FLARE, AS LAYERS (kit.shaft_spec, art.py shaft): lit air between the mirror and the camera, a hot
    core the disc's size and a wide soft halo. It costs no render to change."""
    mn, mv = mirror_frame()
    d = K.unit(CPOS - MC)
    u = K.unit(np.cross(UP, d))
    v = np.cross(d, u)
    c = MC + mn * 12.0 + mv * R_GLASS * 0.2

    def sq(h):
        return [c - u * h - v * h, c + u * h - v * h, c + u * h + v * h, c - u * h + v * h]
    foot = (TX, -610.0)
    return {"mirror_halo": K.shaft_spec(sq(330.0), d, length=500.0, colour=(1.0, 0.95, 0.82), gain=0.022, edge=300.0, fade=1.0, streak=0.0, foot=foot),
            "mirror_core": K.shaft_spec(sq(110.0), d, length=500.0, colour=(1.0, 0.97, 0.88), gain=0.04, edge=120.0, fade=1.0, streak=0.0, foot=foot)}


def main():
    build_faces()
    build_floor()
    build_kerb()
    build_tower()
    build_ladder()
    build_yoke()
    mn, mv = mirror_frame()
    qc = MC + MU * (YK + 46)
    q_front, q_back = qc + 165.0 * (math.cos(math.radians(345)) * mn + math.sin(math.radians(345)) * mv), qc + 165.0 * (math.cos(math.radians(195)) * mn + math.sin(math.radians(195)) * mv)
    if ARGS["mirror"] > 0:
        q_front, q_back = build_mirror()
    build_crank(q_front, q_back)
    build_mast()
    build_desk()
    build_leanto()
    build_plants()
    build_sea()
    build_pinnacles()
    where("the mirror's middle", MC)
    where("the deck's front edge", (TX, TZ - DHW, DK))
    MATS = K.materials(warm=WARM)
    air = K.unwarm(WARM) if WARM else 1.0
    MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * air * MIST_VALUE, far=np.asarray(K.FAR_AIR, float) * air)
    for tier, o in zip(SMOKE_TIERS, (1.0, 0.62, 0.32)):                     # the plume thins as it drifts: the near third at --smoke_opacity
        MATS[tier] = K.mat_wisp(tier, ARGS["smoke_opacity"] * o, 2.4)
    weather.age(MATS)
    K.build({k: v for k, v in MBS.items() if k[0] not in SMOKE_TIERS}, MATS)
    for (mat, piece), m in MBS.items():
        if mat in SMOKE_TIERS:
            m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=False)
    d = SUN_T.copy()
    el = math.atan2(-d[2], math.hypot(d[0], d[1])) + math.radians(ARGS["lift"])
    h = d[:2] / np.linalg.norm(d[:2])
    sun = np.array([h[0] * math.cos(el), h[1] * math.cos(el), -math.sin(el)])
    S.sun(direction=tuple(sun), **SUN)
    S.sc.cycles.transparent_max_bounces = 32                  # the smoke is lumps behind lumps: past eight clear surfaces a sight line came out dark (the log)
    if ARGS["bounce"] > 0:
        K.ground_bounce(S, energy=ARGS["bounce"], sun=sun)
    if ARGS["cloud"] > 0 and CLOUDS:
        K.cloud_shadow([(x, n, up, rx, rn, s * ARGS["cloud"]) for (x, n, up, rx, rn, s) in CLOUDS], sun=tuple(sun), edge=0.6)
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    (S.room.out / "shafts.json").write_text(json.dumps(flare_specs() if ARGS["mirror"] > 0 else {}, indent=1), encoding="utf-8")
    S.render()


main()
