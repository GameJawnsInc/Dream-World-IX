"""HG_WINDPIPE (31707) -- Highgale Heights, the Windpipe. The ground plan.

The Gale Walk's way round: a tunnel through a buttress of rock, from the Offering Shrine's cleft to the Roost. Seen
from the south on the cave camera (pitch 36), the roof cut away:

  - the WAY IN from the shrine: the cleft from the shrine's shelf runs north into the buttress and comes up into the
    picture at its bottom edge, left of centre, as a passage into the chamber (to_shrine, the way back out to
    daylight);
  - the CHAMBER, a long natural hall in the rock, and across it on a slant, from the back-left to the front-right, the
    CRACK: a split in the buttress, TWO PERSONS WIDE AND MORE (1,160; a person is 560), falling away into the dark, the
    wind coming up out of it. (The blockout had it 400 wide, a gap anybody would jump with a plank laid over it; the
    owner, at the art pass: the same fault as the Shrine's gorge, widen it. With it the plank is 1,480 long, the hoist
    and the lever stand EAST of the plank (where a roof slot can put a shaft on the lever), and the crack's look-at
    zone lies at the new near lip.) The
    floor is two halves joined by one thing, the monks' PLANK: a heavy timber walkway laid across the crack, hinged
    at its near end and lowered by a rope from a hoist post at the near lip, the LEVER that works it standing in its
    stone socket a little way back. (The lever and the plank are a [[mechanism]] in the logic pass: the markers
    ``lever``, ``plank_a`` and ``plank_b``; here the plank is down, and its strip is plain walkable floor, so the
    blockout's floor is one piece);
  - the monks' CARVINGS, a frieze along the back wall across the crack: a procession of robed figures walking east,
    heads bowed into the wind, toward a great bird with her wings spread over a row of nine bells;
  - the FAR MOUTH at the back-right: the tunnel runs out north under a rock arch (front piece 10) into daylight, on
    toward the Roost (to_roost). Big grey feathers lie blown in on the floor before it;
  - the light comes through SLOTS in the roof (cut away, never in the picture): shafts of daylight from the south-east
    falling north-west across the chamber, onto the lever, the plank and the frieze. The lever is front piece 11.

Flat at 0; nobody lives here (the cave's battles are the logic pass's).

(east, north) world units; north is into the picture, the camera is south. Camera "cave": canvas row 447 is z -2210,
row 345 is z -1400, row 224 is z 0, row 160 is z +1200; at z 0 the picture is x -1630..+1630 wide, at z -2000 about
x -1100..+1100. The back wall at z +1200 runs out of the top of the picture about 1600 up.

The scene reads the shapes below (the chamber, the crack, the plank, the passages) through this module, so the
picture and the walkmesh cannot drift apart.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("windpipe")
P.notes = [
    "The way round: a tunnel through a buttress, a crack across its floor, the monks' plank lowered over it by a lever.",
    "Light through slots in the roof; the monks' carvings: a procession, a great bird over nine bells; feathers at the far mouth.",
]

BOTTOM = -2200.0                                         # the floor runs off the bottom canvas row here

# ---- the way in from the shrine: a passage up from the bottom edge
ENTRY = [(-470.0, BOTTOM), (-490.0, -1800.0), (-450.0, -1350.0)]
ENTRY_HW = 210.0

# ---- the chamber (counter-clockwise from the way in)
CHAMBER = [(-650.0, -1500.0), (-250.0, -1500.0), (250.0, -1420.0), (800.0, -1250.0), (1150.0, -900.0),
           (1300.0, -400.0), (1320.0, 150.0), (1250.0, 650.0), (1100.0, 950.0), (800.0, 1150.0),
           (250.0, 1230.0), (-350.0, 1220.0), (-900.0, 1080.0), (-1250.0, 750.0), (-1380.0, 250.0),
           (-1350.0, -350.0), (-1200.0, -900.0), (-950.0, -1300.0)]

# ---- the far mouth: out of the chamber's back-right corner, north-north-east (along the camera's line of sight, so its
# floor shows between its walls and the arch is seen face-on), under the arch, into daylight
MOUTH = [(950.0, 900.0), (1150.0, 1720.0)]
MOUTH_HW = 200.0
MOUTH_D = np.array(MOUTH[1]) - np.array(MOUTH[0])
MOUTH_D = MOUTH_D / np.linalg.norm(MOUTH_D)
MOUTH_R = np.array([MOUTH_D[1], -MOUTH_D[0]])           # its right hand (south-east)
ARCH_T = 330.0                                           # the arch stands this far back from the passage's end
ARCH = tuple(np.array(MOUTH[1]) - MOUTH_D * ARCH_T)     # the arch's middle, on the passage's line

# ---- the crack: a split across the chamber from the back-left to the front-right, through both walls
CRACK = [(-1900.0, 160.0), (-1000.0, 100.0), (-300.0, 35.0), (300.0, -80.0), (900.0, -260.0), (1900.0, -560.0)]
CRACK_HW = 580.0                                          # 1,160 across: two persons and more (the owner's rule for a gap with a bridge)
CRACK_PATH = L.smooth_path(CRACK, 8)                     # the cut's own centre line (the scene drops the rock along it)

# ---- the plank: across the crack at x 0, square to it; its strip is walkable (the blockout's floor is one piece)
PLANK_C = np.array([0.0, -22.0])
_t = np.array(CRACK[3]) - np.array(CRACK[2])
CRACK_DIR = _t / np.linalg.norm(_t)                      # the crack's run where the plank crosses (east-south-east)
PLANK_DIR = np.array([-CRACK_DIR[1], CRACK_DIR[0]])      # square to it, north-north-east
PLANK_LEN, PLANK_HW = 1480.0, 130.0                       # the walkable strip: 260 wide (the timbers are 300)
PLANK_A = tuple(PLANK_C - PLANK_DIR * PLANK_LEN / 2)     # its near end (the shrine side), on the hinge
PLANK_B = tuple(PLANK_C + PLANK_DIR * PLANK_LEN / 2)     # its far end, resting on the far lip
PLANK_LEFT = np.array([-PLANK_DIR[1], PLANK_DIR[0]])     # west of the plank

# the hoist post at the near lip beside the plank (its pulley carries the plank's rope), and the lever behind it
HOIST = tuple(np.array(PLANK_A) + PLANK_DIR * 150.0 - PLANK_LEFT * 250.0)      # east of the plank, at the near lip
LEVER = (330.0, -1000.0)                                 # a little way back from it, east of the way to the plank

# ---- the light (the scene's; here so it can be checked without Blender): the roof, cut away from the camera, stands at
# H_ROOF with slots in it, and the sun, high in the south-east, falls through them north-west across the chamber (the
# room's own light, as the Rain Hall's slot window has its own). Each slot is aimed at the spot its shaft lands on (on
# the floor, or where it strikes the back wall): the plank, the lever, the procession and the great bird.
H_ROOF = 3000.0
SUN = np.array([-0.375, 0.33, -0.866])                   # the way the sunlight travels (east, north, up)
SUN = SUN / np.linalg.norm(SUN)
SLOT_AXIS = np.array([-SUN[1], SUN[0]]) / math.hypot(SUN[0], SUN[1])   # a slot's long side: square to the light's run
SLOT_LEN, SLOT_W = 520.0, 150.0


def slot_for(target, h=0.0):
    """The roof slot (its centre) whose shaft strikes ``target`` (x, z) at height ``h``."""
    k = (H_ROOF - h) / -SUN[2]
    return (target[0] - SUN[0] * k, target[1] - SUN[1] * k)


SHAFTS = {                                               # name -> (where it strikes (x, z), at what height)
    "plank": ((0.0, -10.0), 0.0),
    "lever": ((350.0, -1010.0), 0.0),
    "procession": ((-550.0, 1185.0), 650.0),             # on the back wall, across the robed figures
    "bird": ((150.0, 1245.0), 950.0),                    # on the back wall, across the great bird
}
SLOTS = {k: slot_for(t, h) for k, (t, h) in SHAFTS.items()}


def slot_poly(c):
    """A slot's four corners (x, z) round its centre."""
    c = np.asarray(c, float)
    a, w = SLOT_AXIS * SLOT_LEN / 2, np.array([SLOT_AXIS[1], -SLOT_AXIS[0]]) * SLOT_W / 2
    return [tuple(c - a - w), tuple(c - a + w), tuple(c + a + w), tuple(c + a - w)]


# ---- the floor
P.walk.ribbon(ENTRY, ENTRY_HW)
P.walk.poly(CHAMBER)
P.walk.ribbon(MOUTH, MOUTH_HW, caps=(True, False))
P.walk.cut_ribbon(CRACK, CRACK_HW)                       # the crack: no floor (smoothed like CRACK_PATH)
P.walk.ribbon([PLANK_A, PLANK_B], PLANK_HW, smooth=False)  # the plank's strip, laid back across it
P.walk.cut_disc(HOIST, 60)                               # the hoist post
P.walk.cut_disc(LEVER, 55)                               # the lever's socket stone

# ---- doors
P.exit("to_shrine", L.door_zone("south", ENTRY[0][0], ENTRY_HW + 20, 260)(BOTTOM))
_E = np.array(MOUTH[1])
_DEPTH = 260.0
_W = MOUTH_HW + 20
P.exit("to_roost", [tuple(_E + MOUTH_R * _W), tuple(_E - MOUTH_R * _W),
                    tuple(_E - MOUTH_R * _W - MOUTH_D * _DEPTH), tuple(_E + MOUTH_R * _W - MOUTH_D * _DEPTH)])

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-350.0, -850.0), L.FACE["north"])          # the chamber's near half, the crack and the plank ahead
P.arrival(1, (-480.0, -1720.0), L.FACE["north"])         # up the passage from the shrine's cleft
P.arrival(2, (1010.0, 1100.0), 32)                       # in under the arch from the Roost, facing south-west into the cave

# ---- logic zones and spots (what they do is in the field.toml)
# the monks' frieze along the back wall: the procession (x -900..-250) walking east toward the great bird (x -150..+550)
FRIEZE = ((-950.0, 1150.0), (760.0, 1165.0))             # its ends, a little into the rock behind the floor's back edge
PROCESSION = (-560.0, 1190.0)
P.event("procession", L.rect(-780.0, 820.0, -400.0, 1080.0))
CARVING = (180.0, 1240.0)                                # the great bird's middle
P.event("carving", L.rect(-40.0, 900.0, 400.0, 1150.0))
P.event("crack", L.rect(540.0, -1090.0, 860.0, -860.0))  # the near lip, east of the plank and the lever: looking down into it
FEATHERS = (760.0, 660.0)
P.event("feathers", L.rect(600.0, 480.0, 920.0, 780.0))

# for the logic pass: the lever (the mechanism's press zone goes round it) and the plank's two ends
P.marker("lever", LEVER)
P.marker("plank_a", PLANK_A)
P.marker("plank_b", PLANK_B)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "arch", ARCH)
P.piece(11, "lever", LEVER)                              # the lever and its socket stone (the mechanism may swap it)
P.piece(12, "hoist", HOIST)                              # the art pass's: the hoist post, its pulley and the two ropes (the
#                                                          post stands at the near lip and is taller than a walker across the
#                                                          crack: the blockout's audit had him 86 in a hundred hidden)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    print("plank", [tuple(round(c) for c in p) for p in (PLANK_A, PLANK_B)], "hoist", tuple(round(c) for c in HOIST),
          "arch", tuple(round(c) for c in ARCH))
    for k, s in SLOTS.items():
        inside = bool(P.walk.contains(np.array([s[0]]), np.array([s[1]]))[0])
        print(f"slot {k}: {tuple(round(c) for c in s)} (over the floor: {inside}) -> {SHAFTS[k]}")
    for w in P.check(loops, v, t):
        print("WARNING", w)
