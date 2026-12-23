"""HG_FLAGSTAIR (31704) -- the Flag Stair, the ART PASS: the monastery's last steps, where the Bells end and the path begins.

    py studies/aerie-campaign/artpass/art.py render --room flagstair [--spp 160] [--res 100] [--lamps 0] [--cloud 1]

Same camera (out/flagstair/cam.json, checked against the engine before it renders), same ground plan
(plans/flagstair.py: the three levels at 700, 330 and 0, the two flights, both doors, the sentry, every spot). Only the
picture changes. Writes out/flagstair/render_<tag>.npz and out/flagstair/lights.json; ``art.py finish --room flagstair
--unlit unlit`` turns the lamps-on / lamps-out pair into the room's art.

The brief (brief/flagstair.md) in its own order:
  1. the flags: four lines from the flag post to the cliffs (west over the post's look-at spot, up to the cliff each
     side of the door, east to the cliff behind the net), each its own front piece (12-15), and the lowest, parted:
     one half flies loose from the post (16, kit.flag_streamer: it climbs away east, snakes, and ends bare and frayed
     in the air before the shaded face east of the upper flight; THE FLYING HALF below), the other lies along the
     rock by the cairn (kit.flag_fallen). Below it, no flags. No red
  2. the flag post (front piece 10, kit.post): pegged pine lashed to a stake, bell 8 on an arm on its windward side,
     the monks' blue rag at hand height
  3. the stairs (kit.rock_steps): the upper flight dressed, with the Burmecians' scalloped kerb; the lower one rough and
     older, cut through the middle level's lip and standing out of its face in the rock's own beds
  4. the rock: limestone in beds (kit.cliff) in place of the blockout's ramps: the slope on the right is three tiers
     and their shelves, the middle level's front is living rock, the path is the bare bed cut by its joints
     (kit.limestone_floor), paler toward the bottom right
  5. the net: the kit's fog net on the third shelf, square to the wind, and its water's way back to the monastery: a
     line of split bamboo on forked sticks (kit.bamboo_gutter) along the shelf, a fall, and on along the cliff's foot to
     a stone trough by the door. Damp and moss under the net only
  6. the sentry's post, on the shelf east of the middle level: a rough windbreak (kit.rough_wall), a stool, a spear
     rest, a cold brazier (kit.brazier), a water jar
  7. the door: the kit's Burmecian door in a gate front built into an alcove of the cliff, its lamp niche over the
     point, a fish-scale cap. Its lamp is the room's one lamp (``--lamps 0`` renders it out)
  8. the pines: the big one on the west bench (front piece 17) and the one on the cliff edge (11), both bent east,
     roots in a joint
  9. below the lowest level: the lip, the face in shade going blue (kit.cliff(shade=, mist=)), the Mist far down at
     the bottom left, where the massif's south face and the path's own face go into it

WHAT CHANGED IN THE LAND (the floor is the plan's, untouched). The blockout stood a cliff west of the path. Here the
path's west edge is a brink and the massif's south face turns north-west behind the path's corner: this camera looks
28 degrees down, so the only place it can see the Mist is the bottom-left corner, past the path's west end, and only
if that is open air. The cliff on the left is in three pieces, each as tall as the light wants it: a block beside the
middle level (its top the bench the big pine grows on), a low shoulder on it (low, so the middle level and the lower
flight stay in the sun), and the tall wall from the top level on (it shades the door). The slope on the right is
three faces and the shelves on top of them: the sentry's shelf, a second one, and the net's.

THE MIST is small here (two in a hundred of the picture) and it is as high as the camera allows: its surface 1,100
below the path. Deeper, none of it shows; at 1,875 the first build showed nine thousand pixels. The path's own face
goes into the palette's shade under the lip (kit.cliff(shade=)), then into the Mist's colour (mist=), and the massif's
south face the same. Two things measured on the way, both in ARTPASS.md:
  - this room's grade darkens the Mist (it sits in the vignette's corner, and the picture is mostly pale lit rock): at
    the kit's own colour it came out hex 918e9b. MIST_VALUE scales the sea and the colour the rock fades to, together
  - rock that fades while the sun is on it goes WHITE on the way (lit rock plus the glow): snow. The face is taken down
    to the shade first and fades only from 650 below the lip (mist_fade(over=450))

SEAMS. A cliff here is a sheet, and a floor is another: where two meet, a sight line can pass between them and the
render shows the world behind (pale blue; ``holes.py``-style check: no pixel of the render's depth pass is background).
What closed them: a floor laps the lip of the face below it by OVER and runs 100 and more under the foot of the face
above it; two faces that meet at a corner CROSS (each line runs on past the other), or are one line round the corner;
and each face has its own random stream, so changing one does not move the others.

THE FLYING HALF (the review's follow-up). The first one ran level from high on the post across the head of the upper
flight, 560 long, and from the camera its end lay on the east kerb's top: a short line strung between the post and the
kerb, three flags hanging quietly. What this one does, each thing an argument of kit.flag_streamer:
  - it climbs away from its tie all the way and its far third snakes; its end flicks up, bare for the last eighth,
    frayed, with two scraps knotted to it; it is 950 long, three and a half times the flight's width in the picture
  - its end is in open air in front of the shaded face east of the upper flight: 9 game pixels under that shelf's
    lip, 4 over the lighter rock at the face's foot, 30 short of the sentry's spear (try kit.streamer_path against
    out/flagstair/cam.json before building)
  - its flags are the palest and the most torn: every one in strips at its foot, the last half gone, two gone
    altogether. Those two are where the SENTRY stands behind it in the picture (he is 220 tall on the picture and a
    flag there hung across his face); the cord alone crosses his ear tips
  - it runs 10 degrees north of east, not with the wind (28.6): the sun stands in the wind here, so a cord that runs
    with the wind from the post throws its shadows inside the post's own shadow. At 10 its flags' shadows fall apart
    from it, on the head of the lower flight, and its cord's across the floor above that to the sentry's windbreak
  - its first three flags hang in front of the upper flight's lower treads: a cord from this post to the east crosses
    the flight wherever it is tied (the flight stands right beside the post in the picture)
The cairn and the fallen half are drawn from the same random stream as before: the stream is set back to where the
first streaming half left it.

THE CORNER. The path's face where the lip turns north (the picture's bottom-right corner) looks away from the sun and
was the darkest thing in the picture, a hole at its edge (hex 2e354b). One soft light in the Mist's colour from out
over the drop fills it (FILL): hex 5c5e74 in the picture, beside hex 656477 for the shaded face under the west lip at
the same depth. Nothing else takes light from it (the path's floor 1.00 of what it was, the south face beside it 1.07).
(Third polish pass: FILL 600 to 750, the corner's last game pixels hex 5e6075 to hex 636579.)

THE STRONGER PASS (a fresh lamps pair from one paint). Every face but the block takes slabs() on its own beds, joints and
benches, the slope's three faces, the middle level's front, the lip and the south face on rows 9 high (FINE): in the game
the slope on the right was a row of white pillows under the moss and rounded rolls under the sentry, the tall wall top
left a stack of rounded lumps, the path's face rounded bands. The Mist is held calm for 70 round each foot, not 150, with
deeper swells (SEA_SWELL, its level lowered so it meets the rock where it did) and stronger, larger puffs (SEA): in the
gap between the two faces it was one flat lavender field. What the door's builder draws after the lamp niche takes a
stream of its own, so the lamps-on and lamps-out renders differ at the flame and nowhere else. ``--slab 0 --form 0
--door 0`` gives back the fourth pass's rock, Mist and door.

WHAT THE AUDIT DECIDED (occlusion.py on the blockout): every line from the post crosses in front of the top level, and
the pole at the path's far end stood in front of floor. Each line is a front piece; the pole is gone (the lowest line
has parted, and its far end is the cairn, which stands off the floor, behind every walker).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

ARGS = {"cloud": 1.0, "lamps": 1.0,
        "slab": 1.0, "form": 1.0, "door": 1.0}      # the stronger pass: 0 gives back the fourth pass's rock, Mist, door stream
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("flagstair")
PLN = S.room.plan()                 # the plan module
TOP, MID, PATH = PLN.TOP, PLN.MID, PLN.PATH
UPPER, LOWER = PLN.UPPER, PLN.LOWER
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
MIST, SWELL = -1290.0, 110.0        # the Mist: its surface about 1,100 below the path (deeper, and this camera sees none of it)
MIST_VALUE = 1.36                   # its colour, scaled so that this room's grade lands it on the palette's (measured)
EYE = (0.0, -5032.0)                # the camera's plan position
POST, POST_H = (-600.0, -600.0), 960.0
DOOR = (-800.0, 1352.0)             # the door's sill, on the gate front
KERB = 52.0                         # a flight's kerb: the flights' blocks are their treads and this each side
S2Z, S3Z = 740.0, 1085.0            # the second and third shelves of the slope on the right
BENCH = 730.0                       # the bench west of the middle level
LAMP = 750.0                        # the door lamp's light: in the cliff's shade it must warm the gate front without bleaching it
FILL = 750.0                        # the soft light that fills the path's face at the picture's bottom-right corner
STREAM_H, STREAM_L = 555.0, 950.0   # the parted line's streaming half: its tie's height on the post, and the cord left
STREAM_WIND = (math.cos(math.radians(10.0)), math.sin(math.radians(10.0)), 0.17)    # its own direction: a little north of east, climbing
OVER = 5.0                          # how far a floor laps the lip of the face below it (so no sight line passes between them)
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land's lines (plan)
# the path's lip, walked from its north-west corner round the front and on east: the drop is on its right
LIP = [(-1100.0, -650.0), (-1000.0, -1400.0), (-150.0, -2350.0), (1000.0, -2300.0), (1200.0, -1850.0), (1700.0, -1900.0),
       (2400.0, -1850.0)]


def broken_out(line, seed, out=(8.0, 74.0), every=(110.0, 300.0), keep=1700.0):
    """A lip's line broken along its joints (the scale pass): between the corners, blocks 110 to 300 long, each standing its own
    way OUT past the line, never inside it (the floor is the plan's). Straight for up to 1,300 at a stretch and turning
    40 degrees at once, the path's front was a low-polygon shape. East of ``keep`` it is as it was."""
    r = np.random.default_rng(seed)
    res = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        o = np.array([d[1], -d[0]])                              # the drop is on its right
        t = 60.0
        while t < L - 160.0 and b[0] < keep:
            w = min(float(r.uniform(*every)), L - 60.0 - t)
            k = float(r.uniform(*out))
            res += [tuple(a + d * (t + 12.0) + o * k), tuple(a + d * (t + w - 12.0) + o * (k + r.uniform(-8.0, 8.0)))]
            t += w
        res.append(tuple(b))
    return res


LIP = broken_out(LIP, 317047)
# the massif's south face (its lip), walked west from the middle level's corner: the drop is on its left
# (it turns north-west behind the path's corner, so that the bottom-left corner of the picture looks past it at the Mist)
SFACE = [(-1050.0, -652.0), (-1222.0, -660.0), (-1306.0, -604.0), (-1352.0, -322.0), (-1528.0, -172.0), (-1900.0, -110.0), (-2600.0, 40.0),
         (-3600.0, 400.0)]
# the block the bench is the top of: its south face (standing on that lip) and, round the corner, the step west of the
# middle level: one face
BLOCK = [(-3600.0, 412.0), (-2600.0, 52.0), (-1900.0, -98.0), (-1520.0, -160.0), (-1344.0, -312.0), (-1298.0, -590.0), (-1212.0, -650.0),
         (-1176.0, -590.0), (-1182.0, -340.0), (-1244.0, -250.0), (-1238.0, -10.0), (-1182.0, 70.0), (-1182.0, 300.0), (-1246.0, 384.0),
         (-1240.0, 540.0)]
# the feet of the standing faces, each walked so that the face looks to its right. (kit.cliff rounds a line's corners by
# smoothing it, which draws each END in by about a sixth of ``corner``, and it lays the face in whole steps of 18 from
# the start, so the far end may stop up to 27 short of that: where a face must reach a wall, its line runs on past it.
# The middle level's front reaches x = -89.75 with this line, 12 past the cutting's wall; with -86 it stopped at -107.75.)
MIDWALL = [(-1100.0, -677.0), (-80.0, -677.0)]                              # the middle level's front, west of the lower flight
F1 = [(280.0, -686.0), (700.0, -688.0), (900.0, -650.0), (1180.0, -800.0), (1400.0, -970.0), (1850.0, -1160.0), (2400.0, -1250.0)]
F2 = [(-150.0, 590.0), (330.0, 590.0), (450.0, 540.0), (1300.0, -70.0), (1580.0, -430.0), (1980.0, -720.0), (2400.0, -900.0)]
F3 = [(-60.0, 1330.0), (-60.0, 850.0), (20.0, 790.0), (330.0, 790.0), (520.0, 720.0), (1370.0, 110.0), (1650.0, -250.0),
      (2050.0, -540.0), (2400.0, -700.0)]
# the shoulder west of the middle level (low: the middle level stays in the sun): its south face, over the massif's,
# and its east face
SHOULDER = [(-2600.0, 120.0), (-1900.0, -30.0), (-1522.0, -95.0), (-1520.0, 560.0)]
SHOULDER_Z = 1250.0
# the tall wall: its south end standing on the shoulder, its east face beside the top level (it shades the door), the
# back wall with the door's alcove, and the wall behind the net: one face
F4 = [(-2900.0, 470.0), (-1524.0, 470.0), (-1520.0, 1240.0), (-1150.0, 1240.0), (-1130.0, 1375.0), (-470.0, 1375.0), (-450.0, 1240.0), (-60.0, 1240.0),
      (420.0, 1230.0), (753.0, 1045.0), (1603.0, 435.0), (1890.0, 60.0), (2290.0, -240.0), (2600.0, -420.0)]
NET = ((635.0, 777.0), (1414.0, 217.0))                                      # the net's two ends, on the third shelf's lip
NET_RIB = 60.0                                                               # the rib of rock it stands on, above the shelf
CAIRN = (1030.0, -840.0)
# where feet go (the floor is paler and smoother along them)
WAYS_TOP = [[(-500.0, 800.0), (-640.0, 960.0), (-800.0, 1130.0), (-800.0, 1352.0)], [(-500.0, 800.0), (-500.0, 1000.0), (-800.0, 1130.0)]]
WAYS_MID = [[(-500.0, 200.0), (-420.0, 0.0), (-150.0, -260.0), (100.0, -350.0)], [(-420.0, 0.0), (-800.0, -230.0), (-980.0, -250.0)],
            [(-800.0, -230.0), (-650.0, -520.0)]]
WAYS_PATH = [[(100.0, -950.0), (140.0, -1150.0), (520.0, -1420.0), (1200.0, -1500.0), (2400.0, -1520.0)],
             [(140.0, -1150.0), (-300.0, -1500.0), (-700.0, -1500.0)]]


def ways(X, N, lines, width=170.0, core=50.0):
    d = np.minimum.reduce([K.path_dist(X, N, w) for w in lines])
    return np.clip(1 - (d - core) / width, 0, 1) * (0.6 + 0.8 * B.fbm(X / 210.0, N / 210.0 + 7, 2, 23))


def s1z(x, n):
    """The first shelf (east of the middle level): the middle level's own bed, and three more beds on it, each peeled
    back from the shelf's lip (the lip itself is one bed's edge, level: a face's top edge is drawn in rows 18 high, and a
    bed step crossing it made a staircase there)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    r = x - 352.0 + 38.0 * np.sin(n / 170.0) + 26.0 * np.sin(n / 61.0 + 1.0)
    back = sm((K.path_dist(x, n, F1) - 130.0 - 30.0 * np.sin(x / 140.0)) / 44.0)
    return MID + 18.0 * sm(r / 40.0) + back * (66.0 * sm((r - 420.0) / 46.0) + 72.0 * sm((r - 760.0) / 46.0) + 60.0 * sm((r - 1150.0) / 46.0))


def s3z(x, n):
    """The third shelf: level, with the low rib of rock the net stands on (so its gutter has a fall to give the bamboo)."""
    d = K.path_dist(np.asarray(x, float), np.asarray(n, float), [NET[0], NET[1]])
    return S3Z + NET_RIB * sm(1.0 - (d - 28.0) / 34.0)


def bench_z(x, n):
    """The bench west of the middle level: level with the top terrace where it meets it, a step higher to the south."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    return TOP + (BENCH - TOP) * sm((455.0 - n) / 90.0) + 46.0 * sm((x + 26.0 * np.sin(n / 140.0) + 1390.0) / -36.0)


def rounded(line, step, corner, side):
    """A line as kit.cliff rounds it, and the way a face on it looks (cliff's own arithmetic)."""
    P, _s = K._round_line(line, step, corner)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    return P, np.stack([-T[:, 1], T[:, 0]], -1) * (1.0 if side == "left" else -1.0)


def standing(rng, line, foot, top, *, batter, step=18.0, corner=90.0, pin_top=110.0, slab=False, **kw):
    """A standing face (kit.cliff) whose TOP EDGE is known beforehand, so the shelf on top of it can be built to that
    edge: ``foot`` and ``top`` are functions (x, n); ``top`` is read at the top edge itself (the line moved back by the
    batter times the height). Returns (the Face, its top edge (K, 2), its tops (K,)); the edge it returns stands OVER
    out past the face's own, so the shelf built to it laps the face and no sight line passes between the two.
    ``slab``: its bedding (given, or the one kit.cliff would make for itself from ``rng``) in square slabs (slabs())."""
    P, Nn = rounded(line, step, corner, "right")
    ft = np.broadcast_to(np.asarray(foot(P[:, 0], P[:, 1]), float), (len(P),)).copy()
    tp = np.broadcast_to(np.asarray(top(P[:, 0], P[:, 1]), float), (len(P),)).copy()
    for _ in range(2):
        e = P - Nn * (batter * (tp - ft))[:, None]
        tp = np.broadcast_to(np.asarray(top(e[:, 0], e[:, 1]), float), (len(P),)).copy()
    if slab:
        kw["st"] = slabs(kw.get("st") or K.strata(rng, float(tp.max()) - float(ft.min()), float(K._round_line(line, step, corner)[1][-1])))
    f = K.cliff(mb, rng, line, lambda x, n: ft, lambda x, n: tp, side="right", batter=batter, step=step, corner=corner, pin_top=pin_top, **kw)
    return f, P - Nn * (batter * (tp - ft) - OVER)[:, None], tp


def s_near(face, x, n):
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


def anchor(face, x, n, h, out=10.0):
    return face.at(s_near(face, x, n), h, out=out)[0]


def slabs(st, notch=0.1, cut=34.0, bevel=8.0, rough=12.0):
    """The same bedding (the same beds, joints and colours: nothing more is drawn from its stream) with each bed's
    face square: no lean back, no undercut swelling over its lower quarter, no worn round top, only a narrow ``notch``
    (share of the bed) ``cut`` deep at its foot and a small ``bevel`` at its top, and less ``rough``. Seen end-on, the
    village's profile makes every bed a rounded roll; this makes it a slab with a dark parting under it (fourth polish
    pass, for the block's south end)."""
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            k, p = self.bed(X, H)
            fb = self.B.fbm
            o = self.out[k] - cut * (1 - sm(p / notch)) - bevel * sm((p - 0.9) / 0.1)
            jd, blk, dep = self._joints(X, H, k, p)
            o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5
            return o + rough * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 4.0 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
    st.__class__ = Slabs
    return st


def own_strata(rng, line, foot, top, corner, step=18.0):
    """The bedding ``kit.cliff`` would make for itself from ``rng`` (the same call at the same point of the stream), so a
    face that took the default can be given ``slabs()`` with every later draw as it was (the Cloister's, copied)."""
    P, s = K._round_line(line, step, corner)
    ft = np.asarray(foot(P[:, 0], P[:, 1]) if callable(foot) else foot, float)
    tp = np.asarray(top(P[:, 0], P[:, 1]) if callable(top) else top, float)
    return K.strata(rng, float(np.max(tp)) - float(np.min(ft)), float(s[-1]))


def slab_if(st):
    """slabs() when the stronger pass's rock is on (``--slab 0`` gives back the fourth pass's rolls)."""
    return slabs(st) if SLAB else st


# --------------------------------------------------------------------------- the faces
# THE STRONGER PASS: every face but the block (already slabs) takes slabs() on its own beds, joints and benches from its own
# stream. In the game the slope on the right was a row of white pillows under the moss and rounded rolls under the sentry,
# the tall wall top left a stack of rounded lumps, and the path's face below the lip rounded bands
SLAB = ARGS["slab"] > 0
# the slope's three faces, the middle level's front, the lip and the south face on rows 9 high (ARTPASS.md: thin beds want
# a fine mesh; at 18 a block on the slope was still a pillow and a bed under the lip a rounded band)
FINE = 9.0 if SLAB else 18.0
FACES = {}


def build_faces():
    def rng(k):                                               # a stream to each face: changing one leaves the others as they were
        return np.random.default_rng(31704100 + k)
    mist = K.mist_fade(MIST, SWELL, over=450.0)
    # below the path: the lip, then the face going into shade and blue, and into the Mist
    r1 = rng(1)
    FACES["lip"] = K.cliff(mb, r1, LIP, MIST - 400.0, 0.0, side="right", hang=True, batter=0.12, benches=(-330.0, -900.0, -1500.0),
                           bench_w=(50.0, 170.0), relief=44.0, facets=(160.0, 420.0), corner=20.0, shade=(0.0, -420.0, 0.8), mist=mist,
                           lichen=0.25, streaks=0.5, pin=70.0, step=FINE,
                           # (the scale pass: in level beds, thinner and flatter than the cliff's own, like the middle level's front behind it in the
                           # picture: on the cliff's own thick ones each block was as big as the stair, and smooth)
                           st=slab_if(K.strata(rng(18), 400.0 - MIST, 6400.0, out=(-22.0, 28.0), band=(85.0, 190.0), unjointed=0.4, joint=(240.0, 800.0))))
    # the massif's south face, west of the path: from the middle level's height down into the Mist. In thin level beds
    # like the block on it (third polish pass: on the cliff's own thick ones it read in the game as stacked pillows under
    # the block's nose). The default bedding's draws are still made from its stream, into nothing, so its facets and
    # benches' widths are drawn as before; the beds take a stream of their own
    r2 = rng(2)
    K.strata(r2, MID - (MIST - 400.0), float(K._round_line(SFACE, 18.0, 60.0)[1][-1]))
    FACES["south"] = K.cliff(mb, r2, SFACE, MIST - 400.0, MID, side="left", hang=True, batter=0.12, benches=(-260.0, -820.0),
                             bench_w=(60.0, 200.0), relief=70.0, facets=(300.0, 800.0), corner=60.0, shade=(330.0, -300.0, 0.85), mist=mist,
                             lichen=0.3, streaks=0.6, pin=120.0, step=FINE,
                             st=slab_if(K.strata(rng(17), MID - (MIST - 400.0), 4400.0, out=(-22.0, 28.0), band=(80.0, 170.0))))
    # the block above it, up to the bench: in thin level beds like the middle level's front beside it (second polish
    # pass: on the cliff's own thick ones it read as rounded lumps in the game; the beds take a stream of their own).
    # Fourth polish pass: its south end, end-on, still read as rolls: square slabs (slabs()) on rows 9 high
    fb, eb, tb = standing(rng(3), BLOCK, lambda x, n: np.full(np.shape(x), MID - 60.0), bench_z, batter=0.10, relief=32.0, facets=(220.0, 560.0),
                          corner=30.0, lichen=0.5, streaks=0.5, pin_top=90.0, step=9.0,
                          st=slabs(K.strata(rng(16), 560.0, 4400.0, out=(-22.0, 28.0), band=(80.0, 170.0)), notch=0.06, cut=40.0, bevel=4.0, rough=8.0))
    # the middle level's front: living rock, cut by the lower flight
    st = K.strata(rng(4), 380.0, 1100.0, out=(-20.0, 26.0), band=(70.0, 150.0))
    FACES["midwall"] = K.cliff(mb, rng(4), MIDWALL, -12.0, MID, side="right", batter=0.08, relief=26.0, facets=(200.0, 520.0), corner=16.0,
                               st=slab_if(st), step=FINE, lichen=0.3, streaks=0.5, pin_top=100.0)
    f1, e1, t1 = standing(rng(5), F1, lambda x, n: np.full(np.shape(x), -12.0), s1z, batter=0.10, relief=38.0, facets=(220.0, 620.0), corner=70.0,
                          step=FINE,
                          lichen=0.25, streaks=0.4, st=K.strata(rng(15), 620.0, 2400.0, out=(-24.0, 30.0), band=(80.0, 180.0)), slab=SLAB)
    f2, e2, t2 = standing(rng(6), F2, lambda x, n: np.where(x < 352.0, MID, s1z(x, n)) - 12.0, lambda x, n: np.full(np.shape(x), S2Z), batter=0.12,
                          step=FINE, relief=52.0, facets=(260.0, 720.0), corner=90.0, lichen=0.3, streaks=0.5, slab=SLAB)
    f3, e3, t3 = standing(rng(7), F3, lambda x, n: np.where((x < 0.0) & (n > 820.0), TOP, S2Z) - 12.0, lambda x, n: np.full(np.shape(x), S3Z),
                          batter=0.12, step=FINE, relief=46.0, facets=(260.0, 720.0), corner=80.0, lichen=0.3, streaks=0.5, slab=SLAB)
    # the shoulder (low beside the middle level) and the tall wall: its south end, the back wall, the wall behind the net

    def w_foot(x, n):
        # (its corner comes down to the top level inside the shoulder: where the shoulder's own face stands back, this shows)
        return np.where((n < 520.0) & (x < -1640.0), SHOULDER_Z, np.where(x > 0.0, S3Z, TOP)) - 12.0

    def no_gate(x, n, h):                                    # the gate front stands in the alcove: no rock through it
        return ~((x > -1078.0) & (x < -522.0) & (n > 1300.0) & (h < TOP + 940.0))
    r8 = rng(8)
    f4 = K.cliff(mb, r8, F4, w_foot, 2600.0, side="right", batter=0.14, benches=(1560.0, 2080.0), bench_w=(110.0, 260.0), relief=80.0,
                 facets=(330.0, 880.0), corner=78.0, lichen=0.45, streaks=0.6, keep=no_gate, st=slab_if(own_strata(r8, F4, w_foot, 2600.0, 78.0)))
    fs, es, ts = standing(rng(9), SHOULDER, lambda x, n: np.full(np.shape(x), TOP - 12.0), lambda x, n: np.full(np.shape(x), SHOULDER_Z), batter=0.14,
                          relief=70.0, facets=(300.0, 800.0), corner=78.0, lichen=0.45, streaks=0.6, pin_top=150.0, slab=SLAB)
    FACES.update(f1=f1, f2=f2, f3=f3, block=fb, wall=f4, shoulder=fs, e1=e1, e2=e2, e3=e3, ew=eb, e4=es)


# --------------------------------------------------------------------------- the floors and the shelves
def build_floors():
    lip = FACES["lip"].line + OVER * FACES["lip"].nrm
    e1, e2, e3 = FACES["e1"], FACES["e2"], FACES["e3"]
    lo = 150.0 + KERB - OVER                                  # (the path laps under the lower flight's block)
    flight_lo = [(LOWER[0][0] - lo, LOWER[1][1] + OVER), (LOWER[0][0] + lo, LOWER[1][1] + OVER), (LOWER[0][0] + lo, LOWER[0][1]),
                 (LOWER[0][0] - lo, LOWER[0][1])]
    flight_up = [(UPPER[0][0] - 150 - KERB + 3, UPPER[0][1]), (UPPER[0][0] + 150 + KERB - 3, UPPER[0][1]), (UPPER[0][0] + 150 + KERB - 3, UPPER[1][1]),
                 (UPPER[0][0] - 150 - KERB + 3, UPPER[1][1])]

    # ---- the path: the bare bed, cut by its joints, paler toward the bottom right
    def path_bed(X, N):                                       # 0 on the upper bed .. 1 on the one it has peeled back from
        d = K.path_dist(X, N, [(-1300.0, -2250.0), (-420.0, -1840.0), (330.0, -1930.0), (900.0, -1660.0), (1500.0, -1700.0)])
        south = N < np.interp(X, [-1300.0, -420.0, 330.0, 900.0, 1500.0], [-2250.0, -1840.0, -1930.0, -1660.0, -1700.0])
        return np.where(south, sm(d / 16.0), 0.0) * np.clip((K.path_dist(X, N, LIP) - 20.0) / 80.0, 0, 1)      # (none at the lip)

    def path_colour(X, N):
        pale = np.clip((X - 0.45 * N - 300.0) / 2100.0, 0, 1) * 0.9 + 0.25 * path_bed(X, N)
        return K.limestone_floor(X, N, worn=ways(X, N, WAYS_PATH), pale=np.clip(pale, 0, 1), seed=7)

    f1off = K.offset_line(F1, 120.0)
    poly = [tuple(p) for p in lip] + [tuple(p) for p in f1off[::-1]] + [(-1100.0, -640.0)]
    K.plan_floor(mb, poly, lambda X, N: PATH - 11.0 * path_colour(X, N)[1] - 10.0 * path_bed(X, N), lambda X, N: path_colour(X, N)[0],
                 holes=[flight_lo], step=12.5)

    # ---- the middle level: the same bed, clean and pale (the light gathers here): the kit's terrace colour in 'paving',
    # unpaved, with the bed's own joints. (limestone_floor's colour through 'paving' came out of the grade ochre, hex
    # e2ceaf: that material warms what it is given. In 'rock' it came out mottled and a fifth darker.)
    def mid_colour(X, N):
        w = ways(X, N, WAYS_MID)
        _c, g = K.limestone_floor(X, N, worn=w, seed=11, turn=-12.0)
        return K.lerp(K.floor_colour(X, N, worn=w), K.col("rock_crack") * 1.3, (0.6 * g)[..., None]), g

    cut = 150.0 + KERB - OVER                                 # the middle level laps the lower flight's cutting, and its own lip
    mid_poly = [(-1340.0, -650.0 - OVER), (LOWER[0][0] - cut, -650.0 - OVER), (LOWER[0][0] - cut, LOWER[0][1] - OVER), (LOWER[0][0] + cut, LOWER[0][1] - OVER),
                (LOWER[0][0] + cut, -650.0 - OVER), (352.0, -650.0 - OVER), (352.0, 720.0), (-100.0, 720.0), (-100.0, 496.0), (-1340.0, 496.0)]
    K.plan_floor(mb, mid_poly, lambda X, N: MID - 9.0 * mid_colour(X, N)[1], lambda X, N: mid_colour(X, N)[0], holes=[flight_up], step=12.5,
                 mat="paving", uv=lambda X, N: np.stack([np.zeros(np.shape(X)), 0.6 * np.clip(ways(X, N, WAYS_MID), 0, 1)], -1))

    # ---- the top level: the monks' flags, in the cliff's shade
    def top_colour(X, N):
        w = ways(X, N, WAYS_TOP)
        gr = B.fbm(X / 160.0 + 11, N / 160.0, 3, 29)
        damp = 0.8 * np.clip(1 - (np.hypot(X + 360.0, N - 1205.0) - 110.0) / 130.0, 0, 1)
        grime = np.clip((gr - 0.5) * 3.0, 0, 1) * (1 - w) + 0.5 * np.clip((N - 1090.0) / 120.0, 0, 1)
        return K.floor_colour(X, N, damp=damp, worn=w, grime=grime)

    top_poly = [(-1700.0, 496.0), (-95.0, 496.0), (-95.0, 655.0), (-140.0, 655.0), (-140.0, 800.0), (40.0, 800.0), (40.0, 1400.0), (-400.0, 1400.0),
                (-400.0, 1470.0), (-1200.0, 1470.0), (-1200.0, 1400.0), (-1700.0, 1400.0)]
    notch = [(UPPER[0][0] - 150 - KERB + 2, 494.0), (UPPER[0][0] + 150 + KERB - 2, 494.0), (UPPER[0][0] + 150 + KERB - 2, UPPER[1][1]),
             (UPPER[0][0] - 150 - KERB + 2, UPPER[1][1])]
    K.plan_floor(mb, top_poly, TOP, top_colour, holes=[notch], step=20.0, mat="paving",
                 uv=lambda X, N: np.stack([np.clip(1 - (np.abs(X + 780.0) - 620.0) / 120.0, 0.25, 1), 0.6 * np.clip(ways(X, N, WAYS_TOP), 0, 1)], -1))

    # ---- the bench west of the middle level, and the three shelves of the slope on the right
    def shelf_colour(seed, turn, pale=0.0):
        return lambda X, N: K.limestone_floor(X, N, seed=seed, turn=turn, pale=pale, joints=0.9)[0]

    def grooved(zf, seed, turn):
        return lambda X, N: zf(X, N) - 10.0 * K.limestone_floor(X, N, seed=seed, turn=turn, joints=0.9)[1]

    ew = FACES["ew"]
    # (its edge is the block's top edge; it runs on west as the ledge the shoulder stands on, and under every face round it)
    bench = [tuple(p) for p in ew if p[1] < 505.0] + [(-1290.0, 520.0), (-1680.0, 520.0), (-1680.0, 180.0), (-2700.0, 360.0), (-3700.0, 720.0)]
    K.plan_floor(mb, bench, grooved(bench_z, 19, 30.0), shelf_colour(19, 30.0), step=20.0)
    # the ledge under the block's foot, along the south face's lip (the middle level's own height: hardly seen)
    sf = FACES["south"]
    m = sf.line[:, 0] < -1180.0
    K.plan_floor(mb, [tuple(p) for p in (sf.line[m] + OVER * sf.nrm[m])] + [tuple(p) for p in (sf.line[m] - 150.0 * sf.nrm[m])[::-1]], MID,
                 shelf_colour(41, 20.0), step=25.0)
    # the shoulder's top (a sliver of it shows at the picture's left edge)
    e4 = FACES["e4"]
    K.plan_floor(mb, [tuple(p) for p in e4] + [(-1640.0, 640.0), (-2900.0, 640.0), (-2900.0, 150.0)], SHOULDER_Z, shelf_colour(37, 12.0), step=25.0)
    f2off = K.offset_line(F2[1:], 140.0)
    s1 = [(344.0, -650.0)] + [tuple(p) for p in e1 if p[0] > 348.0] + [tuple(p) for p in f2off[::-1]] + [(344.0, 730.0)]
    K.plan_floor(mb, s1, grooved(lambda X, N: s1z(X, N) + 2.0, 23, -24.0), lambda X, N: K.limestone_floor(X, N, seed=23, turn=-24.0, joints=0.9,
                                                                               pale=np.clip((X - 500.0) / 1500.0, 0, 0.7))[0], step=6.0)
    f3off = K.offset_line(F3[2:], 140.0)
    s2 = [tuple(p) for p in e2] + [tuple(p) for p in f3off[::-1]] + [(40.0, 800.0), (-140.0, 800.0)]
    K.plan_floor(mb, s2, grooved(lambda X, N: np.full(np.shape(X), S2Z), 29, 40.0), shelf_colour(29, 40.0, 0.2), step=20.0)

    def s3_damp(X, N):                                        # damp-dark under the net, and nowhere else
        a, b = np.array(NET[0]), np.array(NET[1])
        d = K.path_dist(X, N, [a, b])
        return np.clip(1 - (d - 30.0) / 120.0, 0, 1) * (0.7 + 0.5 * B.fbm(X / 130.0 + 4, N / 130.0, 2, 19))

    f4off = K.offset_line([q for q in F4 if q[0] >= -60.0], 200.0)
    s3 = [tuple(p) for p in e3] + [tuple(p) for p in f4off[::-1]]
    K.plan_floor(mb, s3, grooved(s3z, 31, -36.0),
                 lambda X, N: K.limestone_floor(X, N, seed=31, turn=-36.0, joints=0.9, pale=0.25, damp=s3_damp(X, N))[0], step=20.0)


# --------------------------------------------------------------------------- the stairs, the dressed walls
def build_stairs():
    rng = np.random.default_rng(317042)
    # the lower flight: rough and older, cut through the middle level's lip and standing out of its face
    # (the scale pass: the kit's count gave it five steps 66 high, over a person's shin and more than the upper flight's 62;
    # six, 55 high and 100 deep. The five are drawn and thrown away: the stream is where it was for what follows)
    low = dict(dress=0.15, wear=0.85, kerb="blocks", kerb_size=(KERB, 30.0), cut_to=MID, cut_from=258.0, base=-12.0)
    K.rock_steps(lambda _m, _p=0, _t=B.MB(): _t, rng, LOWER[1], LOWER[0], PATH, MID, 150.0, **low)
    K.rock_steps(mb, np.random.default_rng(317048), LOWER[1], LOWER[0], PATH, MID, 150.0, steps=6, **low)
    # (rock behind the corner of its cutting and the slope's face: one sight line passed between the two sheets)
    A.box(mb("rock"), (308.0, -520.0, 150.0), (100.0, 240.0, 320.0), hexc(K.LIME_BEDS[0]) * 0.7)
    # the upper flight: dressed, the monks' treads between the Burmecians' scalloped kerbs
    K.rock_steps(mb, rng, UPPER[0], UPPER[1], MID, TOP, 150.0, dress=0.9, wear=0.7, kerb="scallop", kerb_size=(KERB, 26.0), base=MID - 12.0,
                 colours=K.MONK_STONE, mat="dressed")
    # the top level's wall: the monks' squared blocks under the Burmecians' scalloped coping, broken by the upper flight
    xw, xe = UPPER[0][0] - 150 - KERB + 1, UPPER[0][0] + 150 + KERB - 1
    n = 492.0
    for (xa, xb, carve) in ((-1310.0, xw, (1, 60.0, 330.0)), (xe, -88.0, None)):
        K.masonry(mb, rng, (xa, n), (xb, n), MID - 6.0, TOP - 16.0, carve=carve, lichen=0.5)
        K.scallop_coping(mb, rng, (xa, n), (xb, n), TOP + 12.0, back=36.0)
    K.masonry(mb, rng, (-96.0, n - 8.0), (-96.0, 668.0), MID - 6.0, TOP - 16.0, lichen=0.4)      # its east return, into the rock
    K.scallop_coping(mb, rng, (-96.0, n - 8.0), (-96.0, 650.0), TOP + 12.0, back=30.0)
    # the cutting the flight climbs through: its two walls
    K.masonry(mb, rng, (xw, 500.0), (xw, UPPER[1][1]), MID + 150.0, TOP - 16.0, course=(70.0, 96.0), lichen=0.3)
    K.masonry(mb, rng, (xe, UPPER[1][1]), (xe, 500.0), MID + 150.0, TOP - 16.0, course=(70.0, 96.0), lichen=0.3)
    K.scallop_coping(mb, rng, (xw, 500.0), (xw, UPPER[1][1]), TOP + 12.0, back=30.0, lobe=74.0)
    K.scallop_coping(mb, rng, (xe, UPPER[1][1]), (xe, 500.0), TOP + 12.0, back=30.0, lobe=74.0)
    # the middle level's lip: a few of the monks' kerb stones left on the living rock
    K.kerb(mb, rng, (-1090.0, -648.0), (-700.0, -648.0), MID + 2.0, inner=40.0, outer=4.0)
    K.kerb(mb, rng, (-520.0, -648.0), (-260.0, -648.0), MID + 2.0, inner=36.0, outer=4.0)
    # dwarf pines in the top wall's joints, bent east, none above its lip
    for x in (-1040.0, -180.0):
        K.bent_pine(mb, rng, (x, n - 14.0, MID + rng.uniform(150, 200)), rng.uniform(110, 140), lean=0.9, boughs=3)
    K.cushions(mb, rng, [(x, n - 22.0 - rng.uniform(0, 8), MID) for x in rng.uniform(-1150, -760, 5)] +
               [(x, n - 22.0, MID) for x in rng.uniform(-270, -120, 2)], size=(11.0, 24.0))


# --------------------------------------------------------------------------- the door
def build_door():
    rng = np.random.default_rng(317043)
    x0, x1, n = -1090.0, -510.0, DOOR[1]
    top = TOP + 950.0
    bs = pick(rng, K.BUR_STONE, 1, 0.03)[0]
    A.box(mb("dressed"), ((x0 + x1) / 2, n + 90.0, (TOP + top) / 2 - 10.0), (x1 - x0 + 24.0, 176.0, top - TOP + 20.0), bs * 0.9)
    K.masonry(mb, rng, (x0, n), (x1, n), TOP + 150.0, top, age="bur")
    K.masonry(mb, rng, (x0 - 14.0, n - 16.0), (x1 + 14.0, n - 16.0), TOP - 10.0, TOP + 150.0, course=(74.0, 84.0), lichen=0.6)   # the monks' plinth
    A.box(mb("dressed"), ((x0 + x1) / 2, n - 8.0, TOP + 160.0), (x1 - x0 + 44.0, 44.0, 20.0), pick(rng, K.MONK_STONE, 1, 0.04)[0] * 1.05)
    K.bur_door(mb, rng, (DOOR[0], n - 18.0, TOP), (0.0, -1.0), width=420.0, height=680.0, open_deg=72.0, lamp=False)
    flame = K.lamp_niche(mb, rng, (DOOR[0], n - 4.0, TOP + 680.0 + 95.0), (0.0, -1.0), w=104.0, h=132.0, lit=LAMPS)
    if ARGS["door"] > 0:
        # (the stronger pass: kit.lamp_niche draws its flame from the stream only when lit, so what was drawn after it came
        # out a little different in the lamps-on and lamps-out renders: a faint speckle on the tile cap in the lamp's layer.
        # What follows takes a stream of its own, the same in both)
        rng = np.random.default_rng(3170431)
    K.scallop_coping(mb, rng, (x0 - 16.0, n - 2.0), (x1 + 16.0, n - 2.0), top, lobe=72.0, proud=32.0, back=170.0)
    K.tile_cap(mb, rng, ((x0 + x1) / 2, n + 66.0, top - 4.0), (322.0, 150.0), 210.0, box=5.0, scale=38.0)
    # what the gate's keepers have left by it: a jar, a basket; cushion plants at the alcove's foot
    K.jar(mb, rng, (x0 + 62.0, n - 62.0, TOP), h=132.0, lid=True)
    K.basket(mb, rng, (x1 - 70.0, n - 60.0, TOP), h=80.0, r=54.0)
    K.cushions(mb, rng, [(-1150.0, 1262.0, TOP), (-1108.0, 1322.0, TOP), (-462.0, 1300.0, TOP)], size=(13.0, 26.0))
    return flame


# --------------------------------------------------------------------------- the net and its water's way home
def build_water():
    rng = np.random.default_rng(317044)
    a, b = np.array(NET[0]), np.array(NET[1])
    al = (b - a) / np.linalg.norm(b - a)
    net = K.fog_net(mb, rng, NET[0], NET[1], S3Z + NET_RIB, bays=2, spout="a", spout_len=70.0)
    out = np.array([al[1], -al[0]])                           # toward the lip (south-west)
    K.moss_line(mb, rng, [(a[0] + out[0] * 22, a[1] + out[1] * 22, S3Z), (b[0] + out[0] * 22, b[1] + out[1] * 22, S3Z)], width=40.0, density=1.4,
                ferns=0.5, fern_size=(34.0, 60.0))
    f3 = FACES["f3"]
    for t in np.linspace(0.06, 0.94, 9):                      # moss down the face under the net, where it drips
        p = a + (b - a) * t
        q, nn = f3.at(s_near(f3, p[0], p[1]), S3Z - 40.0, out=4.0)
        K.moss_streak(mb, rng, tuple(q), float(rng.uniform(140, 300)), float(rng.uniform(60, 140)), (nn[0], nn[1]), density=1.2)
    # the gutter: from the net's spout back along the shelf toward the monastery, a fall at the shelf's end, and on
    # along the cliff's foot over the top level's back edge to the trough by the door
    m = net["mouth"]
    hi = [(m[0] - 10, m[1] + 8, m[2] - 16.0), (330.0, 965.0, S3Z + 62.0), (120.0, 1075.0, S3Z + 50.0), (-2.0, 1128.0, S3Z + 42.0)]
    K.bamboo_gutter(mb, rng, hi, ground=S3Z)
    K.water_fall(mb, rng, (-8.0, 1130.0, S3Z + 30.0), 180.0, width=7.0)
    lo = [(-26.0, 1150.0, TOP + 232.0), (-150.0, 1200.0, TOP + 214.0), (-300.0, 1212.0, TOP + 190.0), (-348.0, 1214.0, TOP + 180.0)]
    K.bamboo_gutter(mb, rng, lo, ground=TOP)
    K.water_fall(mb, rng, (-354.0, 1214.0, TOP + 168.0), 60.0, width=6.0)
    # the trough: the monks' ring, full and dark, a dipper
    cx, cn, cr = -372.0, 1206.0, 96.0
    A.stone_ring(B, mb, rng, (cx, cn, TOP), cr - 42.0, cr, -8.0, 104.0, n=10, colours=K.MONK_STONE, mat="dressed", jitter=(3.0, 0.01))
    th = np.linspace(0, 2 * math.pi, 19)[:-1]
    disc = np.vstack([[(cx, cn, TOP + 88.0)], np.stack([cx + np.cos(th) * (cr - 38), cn + np.sin(th) * (cr - 38), np.full(18, TOP + 88.0)], -1)])
    mb("water").add(disc, hexc("#22343c"), tris=[(0, 1 + k, 1 + (k + 1) % 18) for k in range(18)])
    B.tube(mb("wood"), [(cx - 90, cn - 70, TOP + 98), (cx + 30, cn + 10, TOP + 140)], 6.5, pick(rng, K.POLE, 1, 0.05)[0], sides=5)
    B.lathe(mb("bronze"), [(4, 0), (22, 9), (26, 26)], (cx + 38, cn + 16, TOP + 122), hexc("#b08a3a"), segs=10)


# --------------------------------------------------------------------------- the flag post, bell 8, the flags
def build_flags():
    rng = np.random.default_rng(317045)
    p10 = PIECE["flagpost"]
    post = K.post(mb, rng, (POST[0], POST[1], MID), POST_H, arm=(-1.0, -0.12), arm_len=250.0, arm_at=0.9, piece=p10)
    top = post["top"]
    K.bell(mb, rng, post["arm"] - UP * 4.0, mouth=240.0, piece=p10)                       # bell 8, the last bell
    B.lathe(mb("wood", p10), [(11.0, 0.0), (15.0, 10.0), (13.0, 22.0), (7.0, 34.0), (1.0, 48.0)], tuple(top - UP * 2.0),
            pick(rng, K.POLE, 1, 0.04)[0] * 0.8, segs=8)
    K.blue_rag(mb, rng, post["at"](318.0) + np.array([0.0, -16.0, 0.0]), length=190.0, width=36.0, piece=p10)   # the first way-mark
    wall = FACES["wall"]
    hd = top - UP * 14.0
    FLAG = dict(flag=102.0, gap=136.0)                         # a little larger than the kit's 90: the room is named for them
    # four lines to the cliffs. Each crosses in front of the top level: its own front piece
    # (the west line runs nearly east-west: its flags are seen only when they stream level or higher. ARTPASS.md)
    K.flag_line(mb, rng, anchor(FACES["shoulder"], -1520.0, -120.0, 1205.0), hd, sag=0.06, belly=0.06, swing=(82.0, 102.0), piece=PIECE["flags_w"], **FLAG)
    K.flag_line(mb, rng, hd + UP * 6.0, anchor(wall, -1480.0, 1240.0, 1790.0), sag=0.07, belly=0.05, swing=(58.0, 82.0), piece=PIECE["flags_nw"], **FLAG)
    K.flag_line(mb, rng, hd + UP * 3.0, anchor(wall, -200.0, 1240.0, 1790.0), sag=0.07, belly=0.05, swing=(54.0, 78.0), piece=PIECE["flags_n"], **FLAG)
    K.flag_line(mb, rng, hd - UP * 4.0, anchor(wall, 300.0, 1235.0, 1570.0), sag=0.065, belly=0.04, swing=(50.0, 76.0), piece=PIECE["flags_e"], **FLAG)
    # the lowest line has parted: one half flies from the post, the other lies along the rock by the cairn.
    # (The first streaming half ran level from high on the post across the head of the upper flight and ended, from the
    # camera, on the east kerb's top: a short line strung between the two. This one is tied lower and is 950 long. It climbs
    # away from the post all the way (wind's up part), over the flight's lower treads and the wall east of it, and its far
    # third snakes in front of the shaded face beyond; its bare end is in the air before that face, 9 game pixels under
    # the shelf's lip and 4 over the lighter rock at its foot, 30 short of the spear. Flags 3 and 4 have gone: the sentry stands behind
    # them in the picture, and a flag there would hang across his face. It streams 10 degrees north of east, not the
    # wind's 28.6: the sun stands in the wind, so with the wind its shadows lie inside the post's own; at 10 they fall
    # apart from it, on the head of the lower flight and across the floor above it. Its own random stream.)
    K.flag_streamer(mb, np.random.default_rng(3170451), post["at"](STREAM_H), STREAM_L, wind=STREAM_WIND, piece=PIECE["flags_torn"],
                    droop=0.015, lift=-0.08, wave=0.012, whip=0.06, waves=2.25, phase=1.0, bare=0.135, first=85.0, gap=110.0,
                    flag=FLAG["flag"], torn=1, gone=(3, 4), ribbons=0.3, rags=2, cord=4.6, knot=17.0, turn=(30.0, 60.0),
                    fade=(0.2, 0.45), fray=(30.0, 60.0), start=0,
                    colours=("flag_saffron", "flag_sage", "flag_white", "flag_blue", "flag_white", "flag_blue", "flag_saffron"))
    # the cairn and the fallen half were accepted as they stand: their random stream starts where it did when the first
    # streaming half was drawn from it (the state after that build's streamer)
    rng.bit_generator.state = {"bit_generator": "PCG64", "state": {"state": 37088023498371194873161223628744225416,
                                                                   "inc": 257383513236609651142308111425539876853},
                               "has_uint32": 0, "uinteger": 3163148183}
    f1 = FACES["f1"]
    c = np.array([CAIRN[0], CAIRN[1], PATH])
    top = K.cairn(mb, rng, c, height=235.0, r=92.0)
    # its cord is still round the cairn; it runs over the ground to the face's foot and lies caught along a ledge there,
    # its flags hanging down the rock
    s0, s1 = s_near(f1, 1120.0, -770.0), s_near(f1, 1500.0, -1010.0)
    hs = np.linspace(0.0, 1.0, 7)
    onface = [f1.at(s0 + (s1 - s0) * t, 128.0 + 26.0 * math.sin(t * 5.0) - 30.0 * t, out=7.0) for t in hs]
    nn = onface[3][1]
    K.flag_fallen(mb, rng, [top - UP * 70.0 + (30.0, 14.0, 0.0), c + (88.0, 40.0, 30.0), c + (120.0, 62.0, 4.0), onface[0][0] - UP * 90.0], gap=120.0,
                  caught=0.4)
    K.flag_fallen(mb, rng, [onface[0][0] - UP * 90.0] + [q for q, _n in onface], normal=(nn[0], nn[1], 0.12), gap=104.0, flag=84.0, fade=0.5,
                  caught=0.25)


# --------------------------------------------------------------------------- the sentry's post
def build_sentry():
    rng = np.random.default_rng(317046)
    K.rough_wall(mb, rng, [(470.0, 225.0), (402.0, 100.0), (392.0, -60.0), (436.0, -190.0), (560.0, -262.0)], s1z, height=(175.0, 240.0), thick=92.0,
                 stone=(60.0, 150.0), course=(24.0, 42.0), taper=170.0)
    z = float(s1z(520.0, 0.0))
    w = mb("wood")
    wood = pick(rng, K.POLE, 1, 0.05)[0]
    sx, sn = 505.0, 15.0                                       # the stool: three legs, a round seat
    for k in range(3):
        a = 0.5 + k * 2 * math.pi / 3
        B.tube(w, [(sx + math.cos(a) * 46, sn + math.sin(a) * 46, z), (sx + math.cos(a) * 22, sn + math.sin(a) * 22, z + 168)], 7.0, wood * 0.85, sides=5, rng=rng)
    B.lathe(w, [(40.0, 0.0), (44.0, 8.0), (42.0, 18.0)], (sx, sn, z + 164.0), wood, segs=12, close_top=True)
    rx, rn = 560.0, 120.0                                      # the spear rest: two sticks lashed in a crotch, the spear leaning in it
    B.tube(w, [(rx - 60, rn - 10, z), (rx + 20, rn + 4, z + 330)], 6.5, wood * 0.9, sides=5, rng=rng)
    B.tube(w, [(rx + 70, rn + 10, z), (rx - 12, rn - 4, z + 330)], 6.5, wood * 0.82, sides=5, rng=rng)
    B.tube(mb("rope"), [(rx + 4, rn, z + 272), (rx + 4, rn, z + 292)], 13.0, K.col("rope_pale") * 0.8, sides=7, cap=False)
    B.tube(w, [(rx - 30, rn - 150, z), (rx + 4, rn - 4, z + 300), (rx + 22, rn + 70, z + 452)], 6.0, pick(rng, K.POLE, 1, 0.05)[0], sides=5, rng=rng)
    B.lathe(mb("metal"), [(2, -8), (13, 0), (9, 24), (1, 62)], (rx + 23, rn + 72, z + 450), hexc("#8f949c"), segs=6)
    K.brazier(mb, rng, (600.0, -70.0, float(s1z(600.0, -70.0))), h=150.0, r=62.0)
    K.jar(mb, rng, (652.0, 52.0, float(s1z(652.0, 52.0))), h=150.0, lid=True)
    K.bedroll(mb, rng, (470.0, 120.0, float(s1z(470.0, 120.0))), yaw=1.2, length=170.0, r=36.0)


# --------------------------------------------------------------------------- the pines, the plants, fallen rock
def roots(rng, base, n, reach, piece=0):
    """A pine's roots gripping a joint: a few bent roots from its foot over the rock."""
    base = np.asarray(base, float)
    for k in range(n):
        a = rng.uniform(0, 2 * math.pi)
        dv = np.array([math.cos(a), math.sin(a), 0.0])
        ln = reach * rng.uniform(0.6, 1.1)
        B.tube(mb("bark", piece), [base + UP * 26, base + dv * ln * 0.35 + UP * 10, base + dv * ln * 0.75 - UP * 2, base + dv * ln - UP * 22],
               [12.0, 9.0, 6.0, 3.0], pick(rng, K.PINE_BARK, 1, 0.07)[0] * 0.9, sides=5, cap=False, rng=rng)


def build_plants():
    rng = np.random.default_rng(317047)
    # the big pine on the west bench (front piece 17): bent hard east, its crown over the top level's corner
    bp = (-1400.0, 80.0, float(bench_z(-1400.0, 80.0)))
    K.bent_pine(mb, rng, bp, 500.0, lean=0.62, boughs=6, piece=PIECE["bigpine"])
    roots(rng, bp, 4, 120.0, PIECE["bigpine"])
    # the pine on the cliff edge (front piece 11): rooted in a joint just under the lip, bent over the path
    lipf = FACES["lip"]
    ep, _n = lipf.at(s_near(lipf, -905.0, -1565.0), -70.0, out=4.0)
    K.bent_pine(mb, rng, ep, 640.0, lean=0.6, boughs=5, piece=PIECE["pine"])
    roots(rng, ep + UP * 20.0, 3, 90.0, PIECE["pine"])
    # (the scale pass: its foot was a sawn-off end against the face; three blocks of the lip are wedged round it)
    K.rubble(mb, np.random.default_rng(317049), [tuple(ep + np.array(o)) for o in ((-30.0, -14.0, -30.0), (26.0, -22.0, -34.0), (2.0, -34.0, -44.0))], size=(34.0, 50.0), piece=PIECE["pine"])
    # ledges: cushion plants in the cracks, a dwarf pine or two on the back wall and the shoulder, fallen blocks
    wall = FACES["wall"]
    L = wall.s[-1]
    for j in range(len(wall.benches)):
        for s in np.arange(120.0, L - 100.0, 150.0):
            p = wall.ledge(j, s + rng.uniform(-50, 50), inset=rng.uniform(0.25, 0.7))
            if p is None:
                continue
            u = rng.uniform()
            if u < 0.5:
                K.cushions(mb, rng, [p + (rng.uniform(-40, 40), rng.uniform(-20, 20), 0) for _ in range(int(rng.integers(1, 3)))], size=(13.0, 30.0))
            elif u < 0.62 and p[0] < 300.0:
                K.bent_pine(mb, rng, p, rng.uniform(220, 340), lean=rng.uniform(0.6, 0.85), boughs=int(rng.integers(4, 6)))
            elif u < 0.76:
                K.rubble(mb, rng, [p], size=(28.0, 60.0))
    # cushions and rubble at the faces' feet (none on open floor): the shelves, the bench, the path's north side
    pts, rub = [], []
    for (face, z, k, far) in ((FACES["f2"], None, 16, 0), (FACES["f3"], S2Z, 12, 0), (wall, None, 22, 0), (FACES["f1"], PATH, 12, 0)):
        for s in rng.uniform(60.0, face.s[-1] - 60.0, k):
            q, nn = face.at(s, 0.0)
            i = int(np.clip(np.interp(s, face.s, np.arange(len(face.s))), 0, len(face.s) - 1))
            x, n = face.line[i] + face.nrm[i] * rng.uniform(40.0, 95.0)
            if face is wall:
                zz = S3Z if x > -40.0 else (TOP if n > 500.0 else float(bench_z(x, n)))
                if (x < -40.0 and n > 480.0 and x > -1420.0) or x > 1500.0 or x < -1500.0:
                    continue                                  # not on the top level's floor
            elif face is FACES["f2"]:
                if x < 360.0:
                    continue                                  # not on the middle level's floor
                zz = float(s1z(x, n))
            else:
                zz = z
                if (face is FACES["f3"] and x < 30.0) or (face is FACES["f1"] and x < 780.0):
                    continue                                  # not on the top level's floor, nor on the path's
            if x > 1600.0:
                continue
            (pts if rng.uniform() < 0.7 else rub).append((x, n, zz))
    K.cushions(mb, rng, pts[::2], size=(11.0, 25.0))
    K.rubble(mb, rng, rub, size=(22.0, 52.0))
    # fallen blocks where a floor ends against a shelf that is not floor: they say "not this way"
    K.rubble(mb, rng, [(388.0, 300.0, MID + 8.0), (392.0, 420.0, MID + 8.0), (386.0, -330.0, MID + 8.0), (396.0, -480.0, MID + 8.0), (-118.0, 690.0, TOP),
                       (-112.0, 772.0, TOP + 20.0), (980.0, -700.0, PATH), (862.0, -742.0, PATH)], size=(28.0, 58.0))
    K.cushions(mb, rng, [(382.0, 360.0, MID + 12.0), (390.0, -400.0, MID + 12.0), (-1215.0, -200.0, float(bench_z(-1215.0, -200.0))),
                         (-1240.0, 300.0, float(bench_z(-1240.0, 300.0))), (-1300.0, -480.0, float(bench_z(-1300.0, -480.0)))], size=(14.0, 30.0))


# --------------------------------------------------------------------------- the Mist
# THE STRONGER PASS: the fourth pass's sea (puffs 300 and 135, crease 0.15, top 0.1, form 0.3, held calm for 150 round
# every 280 of both faces' feet) was one flat lavender field in the gap between the two faces: the calm round the feet
# covered most of what the camera sees, and what was left had no form. Calm for less round each foot, and the puffs'
# sunward tops and lee creases stronger and larger, so it reads as swells far down
FOOT_R = 70.0 if ARGS["form"] > 0 else 150.0
SEA_SWELL = 170.0 if ARGS["form"] > 0 else SWELL     # its swells deeper; its level lowered so that it meets the rock where it did
SEA = (dict(crease=0.65, top=0.4, form=0.85, puff=(650.0, 260.0)) if ARGS["form"] > 0 else
       dict(crease=0.15, top=0.1, form=0.3, puff=(300.0, 135.0)))


def build_mist():
    rng = np.random.default_rng(317048)
    # where rock goes into it: along the feet of the massif's south face and of the path's own face
    zs = MIST + 1.75 * SWELL                                 # (where the faces' fade holds the surface: unchanged)
    feet = []
    for key, r in (("south", FOOT_R), ("lip", FOOT_R)):
        f = FACES[key]
        for sv in np.arange(0.0, min(float(f.s[-1]), 4200.0), 280.0):
            q, _n = f.at(sv, zs)
            feet.append((float(q[0]), float(q[1]), r))
    # (this camera sees only the corner of it west of the path, 6,000 off: small puffs, and a box no bigger than that)
    K.mist_sea(mb, rng, MIST - 1.5 * (SEA_SWELL - SWELL), (-3600.0, -3400.0, 200.0, 1400.0), eye=EYE, swell=SEA_SWELL, step=32.0, feet=feet,
               towers=[(-1900.0, -1250.0, 260.0, 150.0)], value=MIST_VALUE, **SEA)


def main():
    build_faces()
    build_floors()
    build_stairs()
    flame = build_door()
    build_water()
    build_flags()
    build_sentry()
    build_plants()
    build_mist()
    MATS = K.materials()
    MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * MIST_VALUE)      # rock fades to the Mist as this room draws it
    weather.age(MATS)
    K.build(MBS, MATS)
    K.sunlight(S)
    if ARGS["cloud"] > 0:
        # one cloud's shadow over the upper right, on the wall behind the net (the net itself and its shelf stay in the sun)
        # and a second over the picture's bottom-left corner: the path's face is lit square by this sun, and the brief has
        # it go into shade; its soft edge leaves the light on the lower flight and the middle level
        K.cloud_shadow([(1380.0, 1000.0, 1700.0, 950.0, 640.0, 0.75 * ARGS["cloud"]), (-1150.0, -2350.0, -500.0, 1000.0, 800.0, 0.55 * ARGS["cloud"])])
    # the path's face where the lip turns north (the picture's bottom-right corner) looks east, away from the sun: lit by
    # the sky alone it was the darkest thing in the picture (hex 2e354b), a hole at the picture's edge more than a drop. A
    # soft light from out over the Mist, in the Mist's colour, fills it to the tone of the shaded face under the west lip.
    # It faces that one stretch of rock from 700 away, below the path's level: the path's floor and the sunlit south face
    # take nothing from it (measured: 1.00 and 1.02 of what they were)
    S.area("MistFill", (1740.0, -2360.0, -300.0), 600.0, colour=(0.84, 0.86, 1.0), power=FILL, aim=(-0.914, 0.406, 0.12))
    if LAMPS:
        S.point("DoorLamp", tuple(np.asarray(flame, float) + np.array([0.0, -95.0, -24.0])), colour=(1.0, 0.6, 0.28), power=LAMP)
    # the door's lamp is the one lamp: its light layer's spot, its reach on the ground, and the ground spot that gives the
    # layer its depth (the sill: every walker is nearer the camera than that, and is not lit by the layer)
    lights = {"door": {"at": [float(v) for v in flame], "reach": [330.0, 640.0], "foot": [DOOR[0], DOOR[1] - 10.0]}}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.render()


main()
