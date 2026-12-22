"""HG_RAINHALL (31702): the art pass for the Rain Hall (M3), the second INTERIOR and the first WET room.

    py studies/aerie-campaign/artpass/art.py render --room rainhall                          (the lamps on)
    py studies/aerie-campaign/artpass/art.py render --room rainhall --tag unlit -- --lamps 0         (the lamps out: the plate. Since the
                                                 stronger pass the plate has alcove b1's bowl on its sill too: the pair is one scene)
    py studies/aerie-campaign/artpass/art.py finish --room rainhall --unlit unlit --glow-gain 1.2 --warm 0.0 --warm-gain 1.2 \
        --green-gain 0.95 --vignette 0.2 --exposure 1.1 --haze 0 --soften 0.5 --value-pos 0.5,0.1,0.3,0.35,0.25,0.2,0.4
                                                                                             (the paint-over, the cut, the lamps' layers)
    py studies/aerie-campaign/artpass/art.py shaft  --room rainhall                          (the shaft's two layers: no render)

Run by Blender through art.py. It builds the room on the blockout's Stage: the same camera, the same plan
(blockout/plans/rainhall.py: the floor, the passage, the basin's footprint, the posts, the alcoves, the front pieces), so
the walkmesh, the door and every marker stay where they are and only the picture changes. Writes
out/rainhall/render_<tag>.npz, out/rainhall/lights.json (the ten lamps) and out/rainhall/shafts.json (the shaft).

Read first: brief/rainhall.md (the ranked list) and ARTPASS.md (*Found on the Rain Hall*).

THE GAME'S WINDOW DECIDED WHERE THINGS HANG. The game shows 224 of the canvas's 448 rows, centred on the walker's feet
raised 324: its top row is 45 for a walker against the back wall and never less, 47 to 60 in the carving's zone, 87 to
99 in the basin's, 110 at the arrival from the Cloister, 167 at the default spawn. The plan's wheel (1,270 up the back
wall) is canvas rows 6 to 71 and its trough (860) row 115: the game would never have shown the wheel whole, and would
have shown the trough to nobody south of the basin. So, WITHOUT MOVING A MARKER:
  - THE WHEEL (WHEEL) is 880 up, 400 across: rows 65 to 115. Whole, with 5 to 18 rows of wall over it, from anywhere in
    the carving's zone, and from the two back corners; its lower half from the basin's zone.
  - THE TROUGH (TROUGH) is 780 up, not 860: rows 116 to 126, six rows under the window's top at the arrival from the
    Cloister, with bell 7 under its middle.
  - THE SLOT (SLIT) is 840 to 980 up, at the south end of the west wall, where the wall meets the passage: rows 111 to
    136. See THE SHAFT.

What the brief ranks, and where it is:
  1. THE STONE (build_walls): the monks' big squared grey blocks (kit.arcade_wall, age 'monk'), damp-dark along every
     foot and in runs under the two joints of the roof, under the gutter of the slot and down the wheel; the Burmecians'
     bluer stone only in what they added (the shrine's posts, the lamp niches, the wheel's boss). The room's cool light
     makes it blue-grey; nothing lights the walls above the alcoves but what the room throws back.
  2. THE RAIN-SHRINE (build_shrine, front piece 11): kit.stone_basin (worn where people sit, folded cloths on its rim),
     kit.water_sheet (the rings where the drops land), two kit.stone_post, kit.trough across them, kit.drip_line (fourteen
     columns of drops, each caught at its own moment), bell 7 (kit.hung_bell) under the trough's middle, the bronze pipe
     from the wheel's boss (kit.bronze_pipe) and the green it leaves (kit.bronze_stain).
  3. THE CARVED WHEEL (build_carving): kit.worn_frieze, the monks' hooded figures in a band along the back wall, and
     kit.rain_wheel in the middle of it: the monks' worn wheel, and cut over it and over the figures each side the
     Burmecians' rain, a rosette of six drops and eight lines of rain, rubbed with blue.
  4. THE PUDDLES (build_floor): four, where the plan has them, which is under two joints of the roof (two lines of damp
     run across the flags and up the walls: JOINT_A, JOINT_B); each kit.still_pools water in the floor's own hollow, dark,
     a mirror, ringed with kit.pebble_ring; the Child's holds kit.leaf_boat.
  5. THE ALCOVES (build_alcoves): eight households, no two alike (kit.alcove_back, kit.pallet, kit.bedroll, kit.jar,
     kit.basket, kit.cloak_on_peg), a lamp to each; the middle east one laid ready for a guest (kit.folded_blanket), a
     child's toy spear on it (kit.toy_spear). THE FOUR IN THE BACK WALL ARE SEEN WHOLE; the three in the east wall and the
     one in the west are seen from the side, a slot nine game pixels wide with the first 90 of its north cheek.
  6. THE SLOT (build_slot): cut through the rock along the sunlight, and SEEN IN SECTION where the rock over the passage
     is sawn away (the west wall is edge-on to this camera: a hole in it is three game pixels wide); a strip of undyed
     cloth tied across its mouth streams in on the wind.
  7. THE FLOOR (build_floor): kit.flagstones in 'wetstone' (its shine painted: wet round the shrine, along the walls'
     feet, under the joints and round each puddle; dry and paler toward the front).

THE SHAFT. The campaign's sun travels east-north-east (STYLE.md: its compass direction never changes), lowered here the
10 degrees a room may (41 degrees up). From an opening in the west wall its light lands 0.545 as far north as it goes
east: from over the slot's look-at zone it would pass west of the drips and land behind the basin. Only from the wall's
south end does it cross the line of drips: so the slot is there, 66 wide and 140 tall, its mouth 840 to 980 up. The
beam crosses the drips at x -160 to -270, between 120 and 370 up (three columns of drops in the sun), and lands on the
basin's water and its north rim at x -120 to 20: beside and behind the Elder, who stands at the south rim with his
back to the camera. He is not in it: he cannot be (he is 360 south of the drips).
In the render the sun comes in through one hole in a wall the light alone sees (build_shell: kit.sun_screen), down the
slot, and lights what it lands on: that is in the plate. THE GLOW IN THE AIR IS A LAYER (kit.shaft_spec ->
out/rainhall/shafts.json -> ``art.py shaft``): no haze volume, nothing in the render the camera sees. Reflections see
it (kit.shaft_mirror): it lies in the Child's puddle (measured: a lamps-out test with and without it; the other three
puddles and the wet flags south of the basin hold none of it). IT IS TWO LAYERS, at two
depths (see main): one layer has one depth, and the shaft passes in front of the west post high up it, where the post's
depth slices are nearer the camera than the floor spot that is right for the rest of it.

THE LAMPS (``--lamps 1``): one in each alcove (a Burmecian niche in the alcove's own stone, or a brass bowl on its
shelf: the alcove holds its light) and one low on each post of the shrine, 150 up, where the wet flags and the east
puddle hold its flame. Each has a random stream of its own, a light of its own and a layer of its own (lights.json).
An alcove's light is a point 70 to 95 out from its flame, in the open (at the flame the niche's own stone took all of
it); a post's is a cone aimed down and out, so its pool lies on the flags in front of the post and none of it climbs
the post. The flames shine a third as hard as the kit's (2.2 against 6: main).

THE LIGHT otherwise: the room's own level, weak and cool (a wide soft cone from under the lid for the floor and the
walls' feet, a light the size of the missing front wall's lower half for the walls, and what the floor throws back up
them, a light the floor's size shining up from just over it: so the walls go dark upward),
the Cloister's daylight along the passage, a breath of light thrown back from the basin onto the wheel. The hall is a shell the light cannot
leak into (build_shell): a lid, the sawn-away walls, the rock over the passage, and round all of it a box with the one
hole. The sawn rock in front of the room is lit by lights of its own, warm-neutral, so that it is a cut surface and
neither a black hole nor part of the room.

Options, for tests: ``--lamps 0`` the lamps out; ``--fill`` scales the room's cool light (both lights) and ``--top`` the
cone from under the lid alone, ``--front`` the front light alone, ``--bounce`` the floor's light back up the walls, ``--door`` the Cloister's daylight, ``--out`` the lights on the sawn rock, ``--wheel`` the
light on the wheel, ``--lamp`` the lamps' power (``--post`` the two posts' alone), ``--b1 0`` alcove b1's lamp back behind its basket, ``--flame`` how hard a flame shines, ``--glow`` how bright a drop is by itself, ``--slot`` the daylight on the
slot's own sides, ``--mirror`` the shaft as reflections see it, ``--sun`` the sun's strength (1 = the outdoor rooms' 5.8); ``--cutlit 0`` the east wall's cut inside the room as before the second polish pass, ``--cut`` the light on it (1 = the second pass's, a tone lighter than the sawn top; the third pass took 0.5); ``--flat 1`` puts every front piece in the
plate (to prove the occlusion audit can fail: ``art.py dry --room rainhall --npz -- --flat 1`` and the audit on it).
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

ARGS = {"lamps": 1.0, "fill": 1.0, "top": 1.0, "front": 1.0, "bounce": 1.0, "door": 1.0, "out": 0.12, "wheel": 1.0, "lamp": 1.0, "post": 1.0, "b1": 1.0, "flame": 1.0, "glow": 0.7, "mirror": 1.0, "sun": 0.5, "slot": 1.0,
        "flat": 0.0, "pebble": 0.8, "cutlit": 1.0, "cut": 0.5,
        # the stronger pass's changes; ``--spec 0 --wet 0.14 --soot 0 --sundrop 0 --frieze 0 --shade 0 --dry 0 --sky 0 --beam 1`` gives
        # back the fourth pass's scene (and ``--b1 0`` its plate)
        "spec": 1.0, "wet": 0.06, "soot": 1.0, "sundrop": 1.0, "frieze": 1.0, "shade": 0.35, "shadow": 0.12, "dry": 1.0, "sky": 1.0, "beam": 1.35}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0
# the blue rubbed into the Burmecians' cuts, gone grey with the years (the seventh pass: the kit's own was cobalt, and the
# drops read as marks stuck on the wall)
RUBBED_HEX = "#5a7690" if weather.ON else K.RAIN_BLUE
RUBBED = K.B.hexc(RUBBED_HEX)

S = BB.Stage("rainhall")
PLN = S.room.plan()                 # the plan module: the shared shapes
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
FRONT, BACK, WEST, EAST = PLN.FRONT, PLN.BACK, PLN.WEST, PLN.EAST
STUB, PASS, PASS_H = PLN.STUB_H, PLN.PASS, PLN.PASS_H
SHELF, ARCH, SHALLOW = PLN.ALCOVE
# HOW DEEP AN ALCOVE GOES (the scale pass). The plan's 260 with a 300 opening holds no one: a person is 530 tall, and the
# pallets in them were 192 to 250 long. A sleeper lies feet to the room, so the recess is 580 deep and a pallet 560; the
# two back alcoves that hold rolled bedding only keep the plan's 260 (SHALLOW)
DEPTH, BED = 580.0, 560.0
BX0, BN0, BX1, BN1 = PLN.BASIN
WALL_TOP = 1750.0                   # the walls run off the top of the picture (row 0 is 1,560 up the back wall)
FAR_W = -1560.0                     # how far west the passage is built: past the picture's left edge
TROUGH = 780.0                      # the trough's underside: 80 under the plan's 860 (the game's window: see the header)
WHEEL = (0.0, 880.0, 200.0)         # the carved wheel on the back wall: (x, up, radius); the plan's is 1,270 up, radius 240
FRIEZE = (760.0, 1000.0)            # the monks' band of figures: the wheel sits in the middle of it
PROUD = 9.0                         # carving stands this far out of the back wall's plane (its blocks stand 4 to 9)
SLIT = (-400.0, -334.0, 840.0, 980.0)       # the slot's mouth on the west wall: (n0, n1, bottom, top)
WATER, PUDDLE_Z = 82.0, -4.0        # the basin's water; a puddle's
SUN_LIFT = -10.0                    # the sun 10 degrees lower (all a room may): the shaft reaches the drips
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = np.array([float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el)])     # the way the sunlight travels
BOX_W = -1600.0                     # the west side of the box the light alone sees: the shaft's hole is in it
MBS = {}
COURSE, BLOCK = (150.0, 185.0), (210.0, 380.0)      # the monks' masonry: big and square
# THE ALCOVE WALLS' COURSES ARE ALL 194 HIGH, on purpose. ``arcade_wall`` cuts every course that STARTS under an opening's
# crown back to the opening's width at that course's foot, right up to the course's top: a course line between the spring
# and the crown leaves a notch over the head as high as the course (the dry run looked through two of them into the
# wall). With courses of 194 the lines fall at 140 (the sill), 389, the spring (570 or 610) and 778: none between a
# spring and a crown, and the one over the heads low enough for the plate behind each ring (and ``head_plate``)
ARCADE_COURSE = (194.0, 194.0)
# THE BACK WALL'S ALCOVES AS DRAWN: (middle, half width). The plan's outer two (660 from the middle, 220 wide) stand
# exactly behind the shrine's posts from this camera (a post hides the back wall from 551 to 736 out, floor to 706 up):
# here they are 806 out and 120 wide, beside the posts. Nothing walks on them; the plan and its markers are as they were
ALC_BACK = [(-806.0, 60.0), (-360.0, 110.0), (360.0, 110.0), (806.0, 60.0)]

# the four puddles, where the plan has them (centre, half sizes, turn). They lie on two lines, which are the roof's joints
POOL_SPEC = [((-450.0, -1400.0), (140.0, 96.0), 12.0), ((230.0, -1120.0), (96.0, 70.0), -20.0), ((-130.0, -700.0), (74.0, 56.0), 30.0),
             ((560.0, -420.0), (66.0, 52.0), -10.0)]
POOLS = K.still_pools(POOL_SPEC, wander=0.16, grit=9.0, across=110.0, seed=3)
JOINT_A = [(-640.0, -1815.0), (-450.0, -1400.0), (-130.0, -700.0), (60.0, -285.0)]      # under one joint of the roof
JOINT_B = [(40.0, -1523.0), (230.0, -1120.0), (560.0, -420.0), (900.0, 301.0)]          # under the other
WAYS = [[(-1500.0, -600.0), (-640.0, -600.0), (-300.0, -440.0), (0.0, -320.0), (300.0, -330.0), (640.0, -480.0), (780.0, -350.0)],
        [(-640.0, -600.0), (-720.0, -200.0), (-710.0, 180.0), (-400.0, 400.0), (0.0, 420.0)], [(0.0, -1300.0), (-60.0, -700.0), (0.0, -320.0)]]


def mb(mat, piece=0):
    return MBS.setdefault((mat, 0 if ARGS["flat"] > 0 else piece), B.MB())


def rs(k):
    """A random stream of its own for each thing: changing one leaves the others where they were."""
    return np.random.default_rng(317020 + k)


def ramp(n):
    """The east wall's sawn edge: the stub's height at the front, climbing to the wall's top by n = -1000."""
    return STUB + (WALL_TOP - STUB) * np.clip((np.asarray(n, float) + 1400.0) / 400.0, 0, 1) ** 1.3


# --------------------------------------------------------------------------- the floor: the monks' flags, wet; the puddles
def wet_at(X, N):
    """How wet the flags are, 0..1: round the shrine, along the back and west walls' feet, under the two joints of the
    roof, round each puddle; drier toward the front."""
    d = np.hypot(np.maximum(np.abs(X) - 540.0, 0), np.maximum(np.abs(N) - 200.0, 0))            # from the basin's edge
    w = 0.95 * np.clip(1 - d / 340.0, 0, 1) ** 1.2
    jd = np.minimum(K.path_dist(X, N, JOINT_A), K.path_dist(X, N, JOINT_B))
    w = np.maximum(w, 0.5 * np.clip(1 - jd / 120.0, 0, 1))
    w = np.maximum(w, 0.55 * np.clip(1 - (BACK - N) / 220.0, 0, 1))
    w = np.maximum(w, 0.4 * np.clip(1 - (X - WEST) / 160.0, 0, 1) * (N > PASS[1]))
    w = w * np.clip(1.1 - 0.6 * np.clip((-500.0 - N) / 1100.0, 0, 1), 0, 1)                     # drier toward the front
    w = w * (0.55 + 0.9 * B.fbm(X / 190.0 + 7, N / 190.0, 3, 23))
    w = np.maximum(w, np.clip((POOLS(X, N) + 4.5) / 4.5, 0, 1))                                   # the hollow each puddle lies in
    return np.clip(w, 0, 1)


def flags(X, N):
    way = np.full(np.shape(X), 1e9)
    for p in WAYS:
        way = np.minimum(way, K.path_dist(X, N, p))
    worn = 0.8 * sm(np.clip(1.25 - way / 120.0, 0, 1))
    c, g, rise, _p = K.flagstones(X, N, size=(430.0, 300.0), worn=worn, wear=0.1, damp=wet_at(X, N), low=0.0, turn=3.0, seed=11)
    front = np.clip((-700.0 - N) / 1000.0, 0, 1)
    # a wet floor is a dark floor. THE DRY FRONT IS THE PALEST (the stronger pass, ``--dry``; 0 gives back 0.62 + 0.10):
    # the cone from under the lid lights the floor's middle most, and it was the floor's lightest part
    c = c * (0.62 + 0.10 * front if ARGS["dry"] <= 0 else 0.55 + 0.24 * front)[..., None]
    if ARGS["shade"] > 0:
        # THE WET FLAGS DARKER STILL (the stronger pass): a wet stone is darker than a dry one of the same stone, and the
        # dry front of the floor keeps its pale grey, so the wet reads as a difference and not as one even blue floor
        c = c * (1.0 - ARGS["shade"] * wet_at(X, N))[..., None]
    # each flag is mottled: old stone, wet in patches (a flag of one even tone is a flat tile at the game's size)
    c = c * (0.86 + 0.28 * B.fbm(X / 75.0 + 11.0, N / 75.0, 3, 31))[..., None] * (0.93 + 0.14 * B.fbm(X / 22.0, N / 22.0 + 5.0, 2, 37))[..., None]
    # under the pipe, from the back wall to the basin: the green its sweat leaves on the flags
    green = np.clip(1 - np.abs(X) / 46.0, 0, 1) * np.clip((N - 150.0) / 60.0, 0, 1) * (0.35 + 0.65 * B.fbm(X / 40.0 + 3, N / 70.0, 2, 29))
    c = K.lerp(c, hexc("#6f9c8a") * 0.8, (0.42 * green)[..., None])
    return c, g, rise


def pave_z(X, N):
    """The flags' own relief (each a little out of level, the joints open), sunk to the water's level along each puddle's
    outline and a little deeper inside it: the water lies in the floor, not on it."""
    _c, g, rise = flags(X, N)
    zf = 0.7 * rise - 8.0 * g
    P = POOLS(X, N)
    s = sm(np.clip((P + 3.0) / 3.5, 0, 1))
    return K.lerp(zf, PUDDLE_Z - 9.0 * sm(np.clip((P - 0.5) * 12.0 / 50.0, 0, 1)), s)


def build_floor():
    floor = [(-830.0, -1795.0), (840.0, -1795.0), (945.0, -1420.0), (945.0, BACK + 25.0), (WEST - 45.0, BACK + 25.0), (WEST - 45.0, PASS[1] + 40.0),
             (FAR_W, PASS[1] + 40.0), (FAR_W, PASS[0] - 45.0), (WEST - 45.0, PASS[0] - 45.0), (WEST - 45.0, -1465.0)]
    K.plan_floor(mb, floor, pave_z, lambda X, N: flags(X, N)[0], step=12.5, mat="wetstone",
                 uv=lambda X, N: np.stack([wet_at(X, N), np.zeros(np.shape(X))], -1))
    K.pool_sheet(mb, POOLS, PUDDLE_Z, (-900.0, -1750.0, 900.0, -250.0), step=6.0, lift=1.0, shallow="#59616f", deep="#2b3242", glint="#9aa6b8",
                 deep_at=36.0, glint_w=8.0, sun=SUN_DIR)

    def floor_z(x, n):
        return float(pave_z(np.array([x]), np.array([n]))[0])
    # THE PEBBLES ARE DARKER than the kit's pale ones (``--pebble``, a scale on each sRGB channel; 1 = the kit's): at the
    # kit's colours the rings were pale blue beads, the lightest things on the floor. At 0.8 they are a third darker in the
    # finished picture, a step lighter than the flags round them (0.67 put them under the flags: dark beads) (the polish pass)
    pebbles = ["#%02x%02x%02x" % tuple(int(round(int(h[i:i + 2], 16) * ARGS["pebble"])) for i in (1, 3, 5)) for h in K.PEBBLE]
    for i, (c, _r, _y) in enumerate(POOL_SPEC):
        K.pebble_ring(mb, rs(30 + i), POOLS, c, z=floor_z, colours=pebbles)
    # the Child's puddle holds a leaf boat
    K.leaf_boat(mb, rs(35), (-486.0, -1392.0, PUDDLE_Z + 1.0), length=72.0, yaw=0.5)


# --------------------------------------------------------------------------- damp
def wall_damp(x, n, up):
    """How damp the walls are, 0..1: along every foot, in the back wall's corners, in a band under each of the roof's two
    joints (where they meet the back wall and the east wall), under the slot's mouth."""
    nz = B.fbm((x + n) / 330.0 + 5.0, up / 260.0, 3, 17)
    foot = np.clip(1 - up / 230.0, 0, 1) ** 1.3 * (0.5 + 1.0 * nz)
    low = 0.5 * np.clip(1 - up / 760.0, 0, 1) * nz
    back = n > BACK - 40.0
    corner = np.clip(1 - np.minimum(np.abs(x - WEST), np.abs(x - EAST)) / 280.0, 0, 1) * back * (0.3 + 0.9 * nz)
    high = np.clip((up - 560.0) / 240.0, 0, 1)
    ja = np.clip(1 - np.abs(x - 464.0) / 200.0, 0, 1) * back * high
    jb = np.clip(1 - np.abs(n - 301.0) / 200.0, 0, 1) * (x > EAST - 40.0) * high
    slot = np.clip(1 - np.abs(n + 367.0) / 130.0, 0, 1) * (x < WEST + 40.0) * (up < SLIT[2] + 20.0)
    return np.clip(np.maximum.reduce([foot, low, 0.7 * corner, 0.6 * ja, 0.6 * jb, 0.6 * slot]), 0, 1)


def runs(k, top, length, width, out, *, density=0.55, strength=0.2, run=(110.0, 260.0), wide=(2.5, 6.0), lo=-1e9, within=None, colour="#39424a", wall="#a9a295",
         mat="dressed", piece=0):
    """WATER'S RUNS DOWN A WALL, the scale pass's. ``kit.wall_runs`` lays its streaks where they fall, all in one plane:
    where two lay over each other the render could not tell which was in front and drew the overlap BLACK, so the back
    wall's upper right wore a dozen hard black bars (one the frieze's whole height). Here no streak is laid over another,
    each starts and ends in a point, there are half as many, and they are fainter. ``lo`` the lowest a run may reach,
    ``within`` (s0, s1) how far to each side of ``top`` they may stray."""
    rng = rs(k)
    top = np.asarray(top, float)
    ou = K.unit(np.array([out[0], out[1], 0.0]))
    al = np.cross(UP, ou)
    laid = []
    for _ in range(int((8 + length / 26.0) * density) * 3):
        if len(laid) >= int((8 + length / 26.0) * density):
            break
        f = rng.uniform(0, 1) ** 0.7
        s, h, w = rng.normal() * width * (0.12 + 0.4 * f), rng.uniform(*run), rng.uniform(*wide)
        z1 = top[2] - f * length
        z0 = max(z1 - h, lo)
        tone = strength * (1.0 - 0.6 * f) * rng.uniform(0.7, 1.0)
        if z1 - z0 < 50.0 or (within is not None and not within[0] < s < within[1]):
            continue
        if any(abs(s - a) < w + b + 3.0 and z0 < d1 + 6.0 and z1 > d0 - 6.0 for (a, b, d0, d1) in laid):
            continue
        laid.append((s, w, z0, z1))
        t = np.array([0.0, 0.18, 0.5, 0.8, 1.0])
        ww = w * np.array([0.15, 0.8, 1.0, 0.7, 0.1])
        mid = np.array([top[0], top[1], 0.0]) + ou * 1.2 + al * s + UP * (z1 + (z0 - z1) * t)[:, None]
        K.quad_grid(mb(mat, piece), np.stack([mid - al * ww[:, None], mid + al * ww[:, None]], 1), K.lerp(hexc(wall), hexc(colour), tone))


# --------------------------------------------------------------------------- the walls: the monks' squared stone, the alcoves
def head_plate(fr, reach=270.0):
    """``arcade_wall`` cuts the course that starts at an opening's spring back to the opening's full width, and closes
    what is left round the head with a plate 110 wide. Under a tall course a NARROW head leaves a hole over the plate's
    corners (the dry run showed 557 pixels of nothing there, at each end of the frieze). This closes the cut up to
    ``reach`` over the spring, behind the blocks; the opening itself stays open."""
    c, right, out, w = np.asarray(fr["c"], float), np.asarray(fr["right"], float), np.asarray(fr["out"], float), float(fr["w"])
    th = np.linspace(0.0, math.pi, 41)
    far = np.minimum((w + 2.0) / np.maximum(np.abs(np.cos(th)), 1e-6), reach / np.maximum(np.sin(th), 1e-6))
    base = c + UP * (fr["spring"] - fr["sill"])

    def P(r):
        return base[None, :] + right[None, :] * (r * np.cos(th))[:, None] + UP[None, :] * (r * np.sin(th))[:, None] - out[None, :] * 0.6
    K.quad_grid(mb("dressed"), np.stack([P(np.full(len(th), w + 0.5)), P(far)], 1), hexc(K.MONK_STONE[0]) * 0.84)


def build_walls():
    # (the arches' rings are 40 deep: at 70 they stood up into the frieze's band)
    kw = dict(thick=DEPTH, age="monk", course=ARCADE_COURSE, block=BLOCK, proud=6.0, ring=40.0, lobe=0.0, key=False, sill_out=22.0, sill_t=42.0, lichen=0.0)
    ax = WEST - 300.0
    # (arcade_wall takes the head's spring from the FIRST opening: crown less its half width. Given the narrow one first
    # and its crown, every head springs 610 up: the wide ones' crowns are at the plan's 720, the narrow ones' at 670)
    back = K.arcade_wall(mb, rs(1), (ax, BACK), (EAST + 300.0, BACK), 0.0, WALL_TOP, [(c - ax, hw) for c, hw in ALC_BACK], SHELF,
                         ARCH - 110.0 + ALC_BACK[0][1], **kw)
    west = K.arcade_wall(mb, rs(2), (WEST, SLIT[1]), (WEST, BACK + 2.0), 0.0, WALL_TOP, [(c - SLIT[1], hw) for c, hw in PLN.ALCOVES_WEST], SHELF, ARCH, **kw)
    east = K.arcade_wall(mb, rs(3), (EAST, BACK + 2.0), (EAST, -1000.0), 0.0, WALL_TOP, [(BACK + 2.0 - c, hw) for c, hw in PLN.ALCOVES_EAST[::-1]],
                         SHELF, ARCH, **kw)
    east = east[::-1]                                                  # in the plan's order: the front one first
    for fr in back + west + east:
        head_plate(fr)
    # the pier between the passage and the slot's mouth: under the mouth and over it
    K.masonry(mb, rs(4), (WEST, PASS[1]), (WEST, SLIT[1]), 0.0, SLIT[2], age="monk", course=COURSE, block=BLOCK, lichen=0.0)
    K.masonry(mb, rs(5), (WEST, PASS[1]), (WEST, SLIT[1]), SLIT[3], WALL_TOP, age="monk", course=COURSE, block=BLOCK, lichen=0.0)
    # the passage's north side, up to its ceiling; a rain sign cut in it by the mouth (the Burmecians': three drops)
    K.masonry(mb, rs(6), (FAR_W, PASS[1]), (WEST, PASS[1]), 0.0, PASS_H, age="monk", course=COURSE, block=BLOCK, lichen=0.25)
    td = K._teardrop(15.0)
    for i, (dx, up) in enumerate(((-60.0, 600.0), (-98.0, 520.0), (-52.0, 450.0))):
        for (grow, d, colr) in ((1.3, 15.0, K.col("rock_crack") * 0.9), (1.0, 16.0, RUBBED)):
            V = np.array([(WEST + dx + grow * p[0], PASS[1] - d, up + grow * p[1]) for p in td] + [(WEST + dx, PASS[1] - d, up + 6.0)])
            mb("dressed").add(V, colr, tris=[(k, (k + 1) % len(td), len(td)) for k in range(len(td))], smooth=False)
    # the east wall's low end, sawn on the slant from the stub up to the wall's top: one face whose top is the cut itself
    ns = np.linspace(-1000.0, -1410.0, 60)
    vs = np.linspace(0.0, 1.0, 40)
    NN, VV = np.meshgrid(ns, vs, indexing="ij")
    HH = VV * ramp(NN)
    tones = pick(rs(7), K.MONK_STONE, 60, 0.045)
    ci = np.floor(HH / 167.0).astype(int)
    off = rs(8).uniform(0, 300.0, 16)
    bi = np.floor((NN + off[np.clip(ci, 0, 15)]) / 300.0).astype(int)
    C = tones[(bi * 7 + ci * 13) % 60]
    jz = np.abs(HH / 167.0 - np.round(HH / 167.0)) * 167.0
    jn = np.abs((NN + off[np.clip(ci, 0, 15)]) / 300.0 - np.round((NN + off[np.clip(ci, 0, 15)]) / 300.0)) * 300.0
    C = C * (1.0 - 0.35 * np.clip(1 - np.minimum(jz, jn) / 8.0, 0, 1))[..., None]
    K.quad_grid(mb("dressed"), np.stack([np.full(NN.shape, EAST), NN, HH], -1), C)
    # damp: the stone itself darker and cooler along every foot, in the corners and under the roof's two joints (the
    # blocks keep their tones and their joints), and on it the water's runs: under each joint, under the slot's mouth
    K.dampen([mb("dressed")], wall_damp)
    runs(9, (464.0, BACK - 10.5, 1740.0), 640.0, 150.0, (0.0, -1.0), lo=FRIEZE[1] + 16.0)                    # JOINT_A meets the back wall
    runs(20, (464.0, BACK - 22.0, 1000.0), 190.0, 100.0, (0.0, -1.0), run=(60.0, 160.0), lo=FRIEZE[0])       # and runs on down across the frieze
    runs(21, (EAST - 10.5, 301.0, 1740.0), 1040.0, 150.0, (-1.0, 0.0))                                       # JOINT_B meets the east wall
    runs(22, (WEST + 13.5, -367.0, SLIT[2] - 4.0), 520.0, 70.0, (1.0, 0.0))                                  # under the slot's mouth
    # (the corners' runs keep to the 40 between the wall's end and the frieze's: laid over the frieze they were in its plane)
    runs(23, (WEST + 20.0, BACK - 10.5, 1500.0), 1100.0, 60.0, (0.0, -1.0), within=(-14.0, 14.0))            # the north-west corner
    runs(24, (EAST - 20.0, BACK - 10.5, 1400.0), 1000.0, 60.0, (0.0, -1.0), within=(-14.0, 14.0))            # the north-east corner
    # THE SILLS' ROLLED EDGES ARE CLOSED (the scale pass). ``arcade_wall`` caps a sill's roll with a smooth-shaded fan on
    # the roll's own ring of points: from this camera the south ends came out black, open pipes. A flat stone disc on each
    for fr in back + west + east:
        for sg in (-1.0, 1.0):
            e = np.asarray(fr["c"], float) + np.asarray(fr["right"], float) * sg * (fr["w"] + 35.8) + np.asarray(fr["out"], float) * 22.0 - UP * 42.0 * 0.42
            th = np.linspace(0.0, 2 * math.pi, 13)[:-1]
            V = e + np.asarray(fr["out"], float) * (18.8 * np.cos(th))[:, None] + UP * (18.8 * np.sin(th))[:, None]
            mb("dressed").add(V, hexc(K.MONK_STONE[0]) * 0.95, tris=[(0, q, q + 1) for q in range(1, 11)], smooth=False)
    return back, west, east


# --------------------------------------------------------------------------- the households
def build_alcoves(back, west, east):
    """Eight households, no two alike, a lamp to each. Returns the flames: [(name, place, the floor spot for its layer)]."""
    flames = []
    def niche(name, k, at, out, foot, w=56.0, h=84.0):
        f = K.lamp_niche(mb, rs(k), at, out, w=w, h=h, lit=LAMPS)
        flames.append((name, f, np.array([out[0], out[1], 0.0]) * 95.0 + UP * 10.0, foot))

    def bowl(name, k, at, foot, r=24.0):
        f = K.bowl_lamp(mb, rs(k), at, r=r, lit=LAMPS)
        flames.append((name, f, UP * 70.0, foot))

    # ---- the four in the back wall (ALC_BACK): the shelf 140 up; the middle two 220 wide, the outer two 120
    for i, fr in enumerate(back):
        x = float(fr["c"][0])
        r = rs(40 + i)
        soot = {2: (-30.0, 292.0), 3: (16.0, 320.0)}.get(i)
        K.alcove_back(mb, rs(50 + i), fr, DEPTH if i in (0, 2) else SHALLOW, soot=soot)
        foot = (x, BACK - 15.0)
        if i == 0:        # one sleeper: a pallet laid head to the back under a blue blanket, a grey cloak on its peg, a brass lamp on the sill
            K.pallet(mb, r, (x - 6.0, BACK + 8.0 + BED / 2, SHELF), (0.0, 1.0), BED, 100.0, blanket=hexc(K.BLUE_CLOTH[0]), cover=(0.0, 0.66), pillow=hexc(K.UNDYED[1]))
            K.cloak_on_peg(mb, rs(60), (x - 24.0, BACK + DEPTH - 2.0, 500.0), (0.0, -1.0), length=290.0, width=100.0)
            bowl("alcove_b0", 70, (x - 30.0, BACK - 6.0, SHELF + 1.0), foot, r=22.0)
        elif i == 1:      # three sleepers: their bedrolls rolled for the day, a basket of washing, a brass lamp on the shelf's edge
            K.bedroll(mb, r, (x - 30.0, BACK + 190.0, SHELF), length=176.0, r=40.0, yaw=0.06)
            K.bedroll(mb, r, (x - 22.0, BACK + 112.0, SHELF), length=182.0, r=40.0, yaw=-0.05)
            K.bedroll(mb, r, (x - 26.0, BACK + 150.0, SHELF + 66.0), length=170.0, r=36.0, yaw=0.02)
            K.basket(mb, r, (x + 66.0, BACK + 60.0, SHELF), h=74.0, r=42.0, full=hexc(K.UNDYED[0]))
            # ON THE SILL'S LIP, in front of the rolls. It stood on the shelf behind the basket, which hid its flame from this
            # camera (found after the pair's finals: the pair's depth differs at nine flames, not ten). ``--b1 0`` puts it
            # back there: the first pass's plate was rendered with it there, and until the stronger pass rendered the pair
            # again the bowl was drawn by its own lamp's layer alone and was not in the plate.
            bowl("alcove_b1", 71, (x - 50.0, BACK - 6.0, SHELF + 1.0) if ARGS["b1"] else (x + 60.0, BACK + 168.0, SHELF), foot)
        elif i == 2:      # an old woman: a pallet under undyed wool, a sage shawl folded at its head, two jars, the lamp in a niche
            K.pallet(mb, r, (x - 30.0, BACK + 8.0 + BED / 2, SHELF), (0.0, 1.0), BED, 140.0, blanket=hexc(K.UNDYED[3]), cover=(0.0, 0.7))
            K.folded_blanket(mb, r, (x - 34.0, BACK + 470.0, SHELF + 24.0), size=(96.0, 70.0), folds=2, colour=hexc("#7f9a6e"))
            K.jar(mb, r, (x + 74.0, BACK + 190.0, SHELF), h=96.0)
            K.jar(mb, r, (x + 76.0, BACK + 90.0, SHELF), h=70.0, lid=True)
            niche("alcove_b2", 72, (x - 30.0, BACK + DEPTH - 2.0, 262.0), (0.0, -1.0), foot)
        else:             # a family's things, stacked for the day: three bedrolls, a small blue cloak on its peg, the lamp in a niche
            K.bedroll(mb, r, (x + 6.0, BACK + 70.0, SHELF), length=100.0, r=36.0, yaw=0.04)
            K.bedroll(mb, r, (x + 8.0, BACK + 142.0, SHELF), length=100.0, r=36.0, yaw=-0.05)
            K.bedroll(mb, r, (x + 7.0, BACK + 106.0, SHELF + 60.0), length=96.0, r=32.0, yaw=0.02)
            K.cloak_on_peg(mb, rs(61), (x + 34.0, BACK + SHALLOW - 2.0, 592.0), (0.0, -1.0), length=170.0, width=76.0, colours=K.BLUE_CLOTH[:2])
            niche("alcove_b3", 73, (x + 16.0, BACK + SHALLOW - 2.0, 290.0), (0.0, -1.0), foot, w=36.0, h=66.0)
    # ---- the three in the east wall and the one in the west: seen from the side. What shows is the north cheek's first
    #      90 and the shelf's north-front corner: the lamp's niche is in that cheek, and what matters lies at that corner
    for i, fr in enumerate(east):
        n0 = float(fr["c"][1])
        r = rs(44 + i)
        K.alcove_back(mb, rs(54 + i), fr, DEPTH)
        foot = (EAST - 20.0, n0 + 150.0)
        niche(f"alcove_e{i}", 74 + i, (EAST + 56.0, n0 + 149.0, 300.0), (0.0, -1.0), foot, w=46.0, h=76.0)
        if i == 1:        # THE GUEST'S: a pallet laid ready, a blanket folded at its foot, and a child's toy spear left on it
            K.pallet(mb, r, (EAST + 14.0 + BED / 2, n0 + 30.0, SHELF), (1.0, 0.0), BED, 200.0, ticking=hexc(K.UNDYED[0]), cover=(0.0, 0.0))
            K.folded_blanket(mb, r, (EAST + 66.0, n0 + 74.0, SHELF + 24.0), size=(84.0, 92.0), folds=3, yaw=0.1, colour=hexc(K.UNDYED[2]))
            # the spear lies along the sill's lip, in the room: all of it is seen (on the shelf the jamb hides its south half)
            K.toy_spear(mb, r, (EAST - 14.0, n0 - 128.0, SHELF + 7.0), (EAST - 9.0, n0 + 122.0, SHELF + 10.0), tassel=K.BLUE_CLOTH[2])
        elif i == 0:      # the front one, where the Weaver airs a bedroll: one roll left, a basket, a blue blanket over the sill
            K.bedroll(mb, r, (EAST + 52.0, n0 - 10.0, SHELF), length=130.0, r=38.0, yaw=math.pi / 2)
            K.basket(mb, r, (EAST + 48.0, n0 + 100.0, SHELF), h=70.0, r=38.0, full=hexc(K.UNDYED[0]))
            K.drape(mb, r, (EAST - 6.0, n0 - 120.0), (EAST - 6.0, n0 + 30.0), SHELF - 2.0, (-1.0, 0.0), over=30.0, drop=(60.0, 100.0), colours=[K.BLUE_CLOTH[0], K.UNDYED[1]])
        else:             # the back one: a pallet under sage wool, a jar at the corner
            K.pallet(mb, r, (EAST + 14.0 + BED / 2, n0 - 34.0, SHELF), (1.0, 0.0), BED, 200.0, blanket=hexc("#7f9a6e"), cover=(0.0, 0.75))
            K.jar(mb, r, (EAST + 40.0, n0 + 108.0, SHELF), h=92.0, lid=True)
    for i, fr in enumerate(west):
        n0 = float(fr["c"][1])
        r = rs(48 + i)
        K.alcove_back(mb, rs(58 + i), fr, DEPTH)
        niche(f"alcove_w{i}", 78 + i, (WEST - 52.0, n0 + 149.0, 300.0), (0.0, -1.0), (WEST + 20.0, n0 + 150.0), w=40.0, h=72.0)
        K.pallet(mb, r, (WEST - 14.0 - BED / 2, n0 - 46.0, SHELF), (-1.0, 0.0), BED, 190.0, blanket=hexc(K.BLUE_CLOTH[3]), cover=(0.0, 0.75))
        K.basket(mb, r, (WEST - 40.0, n0 + 96.0, SHELF), h=66.0, r=36.0, full=hexc(K.UNDYED[1]))
    return flames


# --------------------------------------------------------------------------- the frieze, the wheel
def _figure(mb_, o, right, up, out, w, h, colour, rel=5.0):
    """One of the monks' worn hooded figures (the stronger pass; the Cloister's stronger pass's, copied, not imported). The
    kit's ``_hooded`` is a pointed hood over sloped shoulders in the band's own tone: at the game's size the frieze read
    as a row of pale pointed hoods. Here each figure stands in a sunk panel a third darker, the hood is round over a head
    on square shoulders, the robe widens to its foot, and the face is a deeper shadow: a lighter figure on dark ground.
    It draws nothing from the stream, so every figure stands where it stood and the rain's lines cross the same ones."""
    pw = 0.5 * w                  # (the scale pass: at 0.62 two neighbours' panels lay over each other in one plane, and the overlap came out black)
    pv = [o - right * pw + out * 0.6, o + right * pw + out * 0.6, o + right * pw + up * 1.02 * h + out * 0.6, o - right * pw + up * 1.02 * h + out * 0.6]
    mb_.add(pv, colour * 0.66, quads=[(0, 1, 2, 3)], smooth=False)
    prof = np.array([(-0.44, 0.0), (-0.40, 0.36), (-0.36, 0.55), (-0.24, 0.62), (-0.24, 0.72), (-0.2, 0.84), (-0.11, 0.94), (0.0, 0.97),
                     (0.11, 0.94), (0.2, 0.84), (0.24, 0.72), (0.24, 0.62), (0.36, 0.55), (0.40, 0.36), (0.44, 0.0)])
    P = o + right * (prof[:, 0:1] * w) + up * (prof[:, 1:2] * h)
    k = len(P)
    rr = rel * 1.6
    v = np.vstack([P + out * rr, P, [o + up * 0.45 * h + out * rr]])
    mb_.add(v, colour * 1.04, tris=[(i, i + 1, 2 * k) for i in range(k - 1)], quads=[(k + i, k + i + 1, i + 1, i) for i in range(k - 1)],
            smooth=False)
    f = o + up * 0.78 * h + out * (rr + 1.0)                     # the face, deep in the hood
    mb_.add([f - right * 0.12 * w, f - up * 0.12 * h, f + right * 0.12 * w, f + up * 0.1 * h], colour * 0.45, quads=[(0, 1, 2, 3)])


def build_carving():
    n = BACK - PROUD
    a = (WEST + 40.0, n)
    cx, up, r = WHEEL
    s0 = cx - a[0]
    kit_hooded = K._hooded
    if ARGS["frieze"] > 0:
        K._hooded = _figure                                      # worn_frieze draws each figure through this name
    try:
        K.worn_frieze(mb, rs(10), a, (EAST - 40.0, n), FRIEZE[0], FRIEZE[1], skip=[(s0 - r - 6.0, s0 + r + 6.0)], figure=0.56, gap=0.2, relief=8.0)
    finally:
        K._hooded = kit_hooded
    # the rain, cut down across the wheel and across the monks beside it: (x, top, bottom) from the wheel's middle. The
    # pipe hides the middle line, so there is none; the four outside the wheel go through the monks' figures next to it
    # (the third from the west and the fifth: two lines down each, the figure's hood and shoulders each side of them)
    rain = [(-128.0, 138.0, -104.0), (-64.0, -104.0, -172.0), (64.0, -110.0, -166.0), (128.0, 120.0, -128.0),
            (-392.0, 168.0, -30.0), (-338.0, 96.0, -100.0), (268.0, 150.0, -110.0), (328.0, 178.0, -8.0)]
    K.rain_wheel(mb, rs(11), (cx, n, up), (0.0, -1.0), r, rim=30.0, spokes=8, worn=0.6, petals=6, rain=rain, line=12.0, drop=17.0, blue=RUBBED_HEX)
    # the green the pipe leaves: down the wheel under the boss, and on down the wall to the floor (the pipe hides the
    # first of it from this camera; the wall under the wheel shows it)
    K.bronze_stain(mb, rs(12), (cx, n - 15.0, up - 30.0), 170.0, 70.0, (0.0, -1.0), strength=0.7)
    runs(27, (cx, BACK - 11.0, up - r + 6.0), 470.0, 100.0, (0.0, -1.0), density=0.8, strength=0.4, run=(70.0, 190.0), wide=(4.0, 9.0), colour="#6f9c8a")


# --------------------------------------------------------------------------- the rain-shrine (front piece 11)
def build_shrine():
    p = PIECE["shrine"]
    seats = [(-170.0, BN0 + 35.0), (30.0, BN0 + 35.0), (250.0, BN0 + 35.0)]
    K.stone_basin(mb, rs(13), PLN.BASIN, rim=70.0, height=110.0, seats=seats, piece=p)
    posts = []
    for i, (px, pn) in enumerate(PLN.POSTS):
        posts.append(K.stone_post(mb, rs(14 + i), (px, pn), TROUGH, size=140.0, colours=["#75828c", "#7b8892", "#6f7c86", "#78858f"], piece=p))
    tr = K.trough(mb, rs(16), (-640.0, 0.0), (640.0, 0.0), TROUGH, width=110.0, wall=78.0, lash=(80.0, 1200.0), piece=p)
    # the holes: every 46 along the trough, none over the bell
    holes = [(sg * (118.0 + 46.0 * k), 0.0) for k in range(7) for sg in (-1.0, 1.0)]
    if ARGS["sundrop"] > 0:
        # THE DROPS IN THE SUN (the stronger pass). The shaft crosses the columns at x -164, -210 and -256: their drops are
        # lit by it and shine ('drop_sun', main), the other eleven columns' a little less than before ('drop'): at game
        # size fourteen columns of equally bright ticks read as pins, and the three in the beam no brighter than the rest
        sun = [h for h in holes if -270.0 < h[0] < -150.0]
        drops = K.drip_line(mb, rs(17), [h for h in holes if h not in sun], TROUGH - 2.0, WATER + 3.0, drop=(5.5, 24.0), piece=p)
        drops += K.drip_line(mb, rs(26), sun, TROUGH - 2.0, WATER + 3.0, drop=(5.5, 24.0), colour="#fff6e4", mat="drop_sun", piece=p)
    else:
        drops = K.drip_line(mb, rs(17), holes, TROUGH - 2.0, WATER + 3.0, drop=(5.5, 24.0), piece=p)
    K.water_sheet(mb, (BX0 + 68.0, BN0 + 68.0, BX1 - 68.0, BN1 - 68.0), WATER, drops, piece=p)
    K.hung_bell(mb, rs(18), (0.0, 0.0, TROUGH), mouth=160.0, hook=34.0, piece=p)                  # bell 7
    # folded cloths to sit on, on the south rim; two cups on the north one
    for i, (x, colr) in enumerate(((-330.0, K.BLUE_CLOTH[1]), (140.0, K.UNDYED[1]), (385.0, "#7f9a6e"))):
        K.folded_blanket(mb, rs(19 + i), (x, BN0 + 35.0, 110.0), size=(92.0, 58.0), folds=2, yaw=float(rs(22 + i).uniform(-0.12, 0.12)), colour=hexc(colr), piece=p)
    for i, x in enumerate((-250.0, 310.0)):
        B.lathe(mb("clay", p), [(13.0, 0.0), (19.0, 6.0), (22.0, 36.0), (24.0, 44.0), (20.0, 44.0), (17.0, 8.0)], (x, BN1 - 35.0, 111.0),
                pick(rs(25 + i), K.CLAY, 1, 0.04)[0], segs=12)
    # the pipe from the wheel's boss to the trough's middle: bronze gone green; it empties into the trough
    cx, up, _r = WHEEL
    pipe = [(cx, BACK - PROUD - 22.0, up), (cx, BACK - 70.0, up - 1.0), (cx, 330.0, up - 3.0), (cx, 92.0, up - 5.0), (cx, 42.0, up - 8.0), (cx, 18.0, TROUGH + 70.0)]
    K.bronze_pipe(mb, rs(28), pipe, r=15.0, collars=(1, 2, 3))
    # (the green down the trough's face under it is gone, the scale pass: its runs went 60 past the trough's underside and hung
    # in the air across the bell's hook, which came out in pieces)
    return posts, tr


def soot(flames):
    """THE LAMP NICHES ARE SOOTED (the stronger pass). The niches are the Burmecians' pale blue stone, and a flame a hand
    away lit it blue-white: at game size each post carried an icy horseshoe round its flame (the whitest stone in the room
    was a niche). A lamp that has burned in a niche for a year blackens it: the stone round each flame, most above it, is
    darkened toward a warm soot, so the flame's light on it comes out a warm glow. ``K.dampen`` on the stone's batches
    (the kit is untouched): all of it within 44 of a flame (the niche's band), none past 154; the posts' blocks and the
    alcoves' backs take only the edge of it."""
    pts = np.array([np.asarray(f, float) for (_n, f, _o, _ft) in flames])

    def where(x, n, up):
        d = np.full(np.shape(x), 1e9)
        for (fx, fn, fz) in pts:
            dz = up - fz
            dz = np.where(dz > 0, dz * 0.55, dz * 1.6)                 # it climbs: soot rises over a flame, little falls below it
            d = np.minimum(d, np.sqrt((x - fx) ** 2 + (n - fn) ** 2 + dz ** 2))
        return np.clip(1.4 - d / 110.0, 0, 1) ** 0.7               # all of it to 44 out (the niche's band), none past 154
    K.dampen([mb("dressed"), mb("dressed", PIECE["shrine"])], where, tint=(0.36, 0.29, 0.23), strength=0.9 * ARGS["soot"])


def mat_drop_shade(name="drop", glow=0.05, diffuse=0.3, rough=0.3, spec=0.3, lift=0.4):
    """A drop OUT OF THE SUN (the stronger pass; ``kit.mat_drop`` with a dim body, copied, the kit untouched). The kit's
    drop is white, glossy (roughness 0.08) and bright by itself: in the lamps-on render every drop near a lamp took a hard
    glint of it, the lamps' layers carried them, and at game size fourteen columns of white pins stood in front of the
    alcoves. Water is clear: its body takes ``diffuse`` of the light a white stone would, its shine is softer (``rough``,
    ``spec``), and it glows ``glow`` of its colour. The colour goes through a gamma of ``lift`` first: ``drip_line``
    draws each drop's trail in a fraction of its colour (0.42 down to 0.14), and in this dim body that was a dark thread
    over every drop; lifted, a trail is a faint pale streak. The three columns in the shaft keep the kit's drop ('drop_sun')."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    raw = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    colr = B._n(nt, "ShaderNodeGamma")
    L(raw.outputs["Color"], colr.inputs["Color"])
    colr.inputs["Gamma"].default_value = lift
    dim = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(colr.outputs["Color"], dim.inputs[0])
    dim.inputs["Scale"].default_value = diffuse
    b = B._principled(nt, rough, spec)
    L(dim.outputs["Vector"], b.inputs["Base Color"])
    e = nt.nodes.new("ShaderNodeEmission")
    L(colr.outputs["Color"], e.inputs["Color"])
    e.inputs["Strength"].default_value = glow
    ad = nt.nodes.new("ShaderNodeAddShader")
    L(b.outputs["BSDF"], ad.inputs[0]); L(e.outputs["Emission"], ad.inputs[1])
    L(ad.outputs["Shader"], out.inputs["Surface"])
    return m


def build_post_lamps():
    """One lamp low on each post's south face, 150 up: the wet flags hold its flame, and the east puddle."""
    out = []
    for i, (px, pn) in enumerate(PLN.POSTS):
        f = K.lamp_niche(mb, rs(80 + i), (px, pn - 70.0, 150.0), (0.0, -1.0), w=60.0, h=92.0, lit=LAMPS, piece=PIECE["shrine"])
        out.append((("post_w", "post_e")[i], f, np.array([0.0, -60.0, 30.0]), (px, pn - 215.0)))
    return out


# --------------------------------------------------------------------------- the slot, seen in section; its cloth
def slot_geometry():
    """The slot is a straight hole along the sunlight. Returns its mouth (four points on the west wall) and where its north
    side, carried back up the light, meets the plane the rock over the passage is sawn at (n = PASS[1])."""
    n0, n1, h0, h1 = SLIT
    mouth = np.array([(WEST, n0, h0), (WEST, n1, h0), (WEST, n1, h1), (WEST, n0, h1)])
    t = (n1 - PASS[1]) / SUN_DIR[1]                  # back up the light until the north side is at the sawn plane
    back = mouth - SUN_DIR * t
    return mouth, back


def build_slot():
    mouth, back = slot_geometry()
    n0, n1, h0, h1 = SLIT
    # the slot's north side, its floor and its roof, inside the rock that is left: daylight on them (they emit it: the sun
    # runs along the slot and touches none of them); paler toward the daylight end
    lit, dim = hexc("#aab8cf") * 0.16 * ARGS["slot"], hexc("#6f7b93") * 0.1 * ARGS["slot"]
    if ARGS["sky"] > 0:
        # THE SLOT'S FAR END IS THE DAY (the stronger pass, ``--sky``): its north side was one even pale lavender, a blade
        # in the sawn rock. Now it runs from the warm white of the sunlit day at its outer end to the room's dim at its
        # mouth, so it reads as a window the shaft comes in by
        lit, dim = hexc("#fff0d6") * 0.5 * ARGS["sky"] * ARGS["slot"], hexc("#6f7b93") * 0.07 * ARGS["slot"]
    # A HOLE THROUGH BUILT STONE (the scale pass). Its north side was one smooth card, white over half its length, and with
    # the cloth it read as plates hung in the air. Now the light falls off fast from the outer end, as a tunnel's does;
    # the side is laid in four courses of blocks whose joints run in along the slot; and where the rock is sawn a lining of
    # the monks' squared stone, cut through with it, follows the slot over and under: a window seen in section
    m = mb("daylit")
    rb = rs(33)
    ts, hs = np.linspace(0.0, 1.0, 49), np.linspace(0.0, 1.0, 25)
    T, Hh = np.meshgrid(ts, hs, indexing="ij")
    lo_, hi_ = mouth[1], mouth[2]
    V = lo_ + (hi_ - lo_) * Hh[..., None] + (back[1] - mouth[1]) * T[..., None]
    fall = (0.04 + 0.96 * T ** 5) * (0.72 + 0.28 * Hh)                      # (the sky is over it: its foot is the darker)
    C = dim + (lit * 0.62 - dim) * fall[..., None]
    ci = np.minimum((Hh * 3).astype(int), 2)
    shift = np.array([0.0, 0.5, 0.2])[ci]
    u = T * 3.2 + shift
    C = C * np.array(rb.uniform(0.82, 1.06, 24))[(np.floor(u).astype(int) * 5 + ci * 7) % 24][..., None]
    C = C * np.where((np.abs(u - np.round(u)) < 0.035) | (np.abs(Hh * 3 - np.round(Hh * 3)) < 0.06) & (Hh > 0.02) & (Hh < 0.98), 0.5, 1.0)[..., None]
    K.quad_grid(m, V, C)
    m.add([mouth[0], mouth[1], back[1]], np.array([dim * 0.7, dim * 0.7, lit * 0.34]), tris=[(0, 1, 2)])                # the floor
    m.add([mouth[3], mouth[2], back[2]], np.array([dim * 0.6, dim * 0.6, lit * 0.3]), tris=[(0, 1, 2)])                 # the roof
    for (a, b, sg) in ((back[1], mouth[1], -1.0), (back[2], mouth[2], 1.0)):                                             # the lining, sawn
        a, b = np.array([a[0], PASS[1], a[2]]), np.array([b[0], PASS[1], b[2]])
        cuts = np.concatenate([[0.0], np.sort(rb.uniform(-0.05, 0.05, 2) + np.array([0.34, 0.67])), [1.0]])
        for t0, t1 in zip(cuts[:-1], cuts[1:]):
            q0, q1 = a + (b - a) * (t0 + 0.012), a + (b - a) * (t1 - 0.012)
            w = UP * sg * 62.0
            o = np.array([0.0, -3.0, 0.0])
            mb("dark").add([q0 + o, q1 + o, q1 + o + w, q0 + o + w], pick(rb, K.MONK_STONE, 1, 0.05)[0] * 0.5, quads=[(0, 1, 2, 3)], smooth=False)
    # the cloth: a strip of undyed wool tied across the mouth, its ends streaming in on the wind (the wind blows the way the
    # light travels: the slot faces into it). The one thing in the room that the wind moves
    B.tube(mb("rope"), [(WEST + 3.0, n0 + 4.0, h0 + 96.0), (WEST + 3.0, n1 - 2.0, h0 + 84.0)], 3.5, K.PALE_ROPE * 0.8, sides=5)
    # (the scale pass: ``kit.blue_rag``'s tails were 270 long, 36 wide and seven points each, two flat boards; these are three
    # torn strips 22 to 26 wide, 95 to 165 long, each tied at a place of its own along the line (from one knot they were a white
    # bird in flight), with a wave in it, sinking as the wind lets go of it)
    rc = rs(31)
    knot = np.array([WEST + 6.0, 0.5 * (n0 + n1), h0 + 90.0])
    wool = pick(rc, K.UNDYED, 3, 0.05) * 0.64
    w_ = K.unit(np.array([K.WIND[0], K.WIND[1], 0.0]))
    side = np.cross(UP, w_)
    for i, (ln, wd, drop, veer) in enumerate(((165.0, 26.0, 0.75, 0.02), (125.0, 24.0, 1.25, -0.06), (95.0, 22.0, 2.1, 0.08))):
        t = np.linspace(0.0, 1.0, 22)
        d = K.unit(w_ + side * veer)
        pts = knot + np.array([0.0, (-22.0, 2.0, 25.0)[i], (3.0, 0.0, -3.0)[i]]) + d * (ln * t)[:, None] + UP * (-drop * ln * 0.62 * t ** 1.7 + ln * 0.06 * np.sin(t * 9.0 + i) * t)[:, None] + side * (ln * 0.08 * np.sin(t * 8.0 + 2 * i) * t)[:, None]
        turn = 0.3 * np.sin(t * 7.0 + 1.3 * i)
        K.ribbon(mb("cloth"), pts, wd, UP * np.cos(turn)[:, None] + side * np.sin(turn)[:, None], (wool[i] * (0.86 + 0.2 * np.cos(t * 7.0 + 1.3 * i))[:, None]), taper=0.85)
    return mouth, back


def sawn_colour(X, N, seed=41):
    """Rock cut through, seen from above: flat, dark, a slow mottling and nothing else."""
    m = B.fbm(X / 420.0 + seed, N / 420.0, 3, seed)[..., None]
    c = K.lerp(hexc("#5d5a5c"), hexc("#4c4a4f"), m)
    u = X * 0.94 + N * 0.34                                     # the saw's marks: long faint streaks across the cut, a little off east-west
    v = -X * 0.34 + N * 0.94
    c = c * (0.84 + 0.32 * B.fbm(u / 600.0 + seed, v / 16.0, 2, seed + 9))[..., None]
    return c * (0.92 + 0.16 * B.fbm(X / 90.0, N / 90.0 + seed, 2, seed + 4))[..., None]


def section_colour(X, Hh, seed=43):
    """Rock cut through, seen from the side: the same dark stone, its level beds a little lighter and darker."""
    bed = B.fbm(np.zeros(np.shape(Hh)) + seed, Hh / 130.0, 2, seed)[..., None]
    c = K.lerp(hexc("#605d60"), hexc("#48464c"), bed)
    c = c * (0.86 + 0.28 * B.fbm(X / 500.0 + seed, Hh / 14.0, 2, seed + 9))[..., None]          # the saw's marks, level
    return c * (0.93 + 0.14 * B.fbm(X / 150.0, Hh / 60.0 + seed, 2, seed + 4))[..., None]


def build_sawn(back):
    """Everything the saw left: the rock's cut top in front of the room and west of it, the east wall's slanted cut, the
    rock over the passage cut at the passage's north side (with the slot cut open in it), and the stub (front piece 10)."""
    # ---- the cut top, at the stub's height: south of the room, west of it south of the passage, east of it at the front
    # (it runs in under the stub to 40 from the floor's edge: the stub's stones have joints)
    south = [(-2400.0, -3000.0), (2400.0, -3000.0), (2400.0, -1420.0), (939.0, -1410.0), (849.0, -1760.0), (810.0, -1790.0), (-800.0, -1790.0),
             (-839.0, -1760.0), (-919.0, -1460.0), (-919.0, PASS[0] - 40.0), (-2400.0, PASS[0] - 40.0)]
    K.plan_floor(mb, south, STUB - 1.0, sawn_colour, step=14.0, mat="dark")
    # the rock east of the hall, cut level at the walls' top (behind the east wall, north of the slant)
    cap = [(EAST - 2.0, -998.0), (2400.0, -998.0), (2400.0, 1600.0), (EAST - 2.0, 1600.0)]
    K.plan_floor(mb, cap, WALL_TOP, sawn_colour, step=120.0, mat="dark")
    # ---- the east wall and the rock behind it, cut on the slant: the wall's own stone a tone lighter than the rock
    ns = np.linspace(-1425.0, -995.0, 44)
    xs = np.concatenate([np.linspace(EAST - 1.0, EAST + 96.0, 4), np.linspace(EAST + 100.0, 2400.0, 14)])
    NN, XX = np.meshgrid(ns, xs, indexing="ij")
    C = sawn_colour(XX, NN) * np.where(XX < EAST + 98.0, 1.25, 1.0)[..., None]
    K.quad_grid(mb("dark"), np.stack([XX, NN, ramp(NN)], -1), C)
    # ---- the rock over the passage, cut at n = PASS[1]: three flat pieces round the slot's open side
    n = PASS[1] + 0.5                                          # (a hair inside the wall's corner: no sliver between them)
    xb = float(back[1][0])                                     # where the slot's north side meets the cut
    hb0, hb1 = float(back[1][2]), float(back[2][2])

    def patch(c00, c10, c11, c01, nu=24, nv=24):
        u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij")
        Xp = (1 - u) * (1 - v) * c00[0] + u * (1 - v) * c10[0] + u * v * c11[0] + (1 - u) * v * c01[0]
        Hp = (1 - u) * (1 - v) * c00[1] + u * (1 - v) * c10[1] + u * v * c11[1] + (1 - u) * v * c01[1]
        K.quad_grid(mb("dark"), np.stack([Xp, np.full(Xp.shape, n), Hp], -1), section_colour(Xp, Hp))
    patch((FAR_W, PASS_H), (xb, PASS_H), (xb, WALL_TOP), (FAR_W, WALL_TOP), 40, 70)
    patch((xb, PASS_H), (WEST, PASS_H), (WEST, SLIT[2]), (xb, hb0), 10, 12)                # under the slot
    patch((xb, hb1), (WEST, SLIT[3]), (WEST, WALL_TOP), (xb, WALL_TOP), 10, 50)            # over it
    # the cut line along the passage's ceiling
    A.box(mb("dark"), ((FAR_W + WEST) / 2, n - 2.0, PASS_H + 5.0), (WEST - FAR_W, 6.0, 10.0), hexc("#3a383c"))
    # ---- the stub (front piece 10): the walls' feet left standing 110 high, their tops the cut
    p = PIECE["front"]
    r = rs(32)
    run = [(FAR_W, PASS[0]), (WEST, PASS[0]), (WEST, PLN.CHAMFER[0][1]), (PLN.CHAMFER[0][0], FRONT), (PLN.CHAMFER[1][0], FRONT), (EAST, PLN.CHAMFER[1][1])]
    for a, b in zip(run[:-1], run[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L = float(np.linalg.norm(d))
        u = d / L
        out = np.array([u[1], -u[0]])                          # the floor runs counter-clockwise: outside is to the right
        Rm = np.array([[u[0], out[0], 0.0], [u[1], out[1], 0.0], [0.0, 0.0, 1.0]])
        s = -18.0
        while s < L + 18.0:
            ln = float(r.uniform(170.0, 310.0))
            s1 = min(s + ln, L + 18.0)
            if L + 18.0 - s1 < 90.0:
                s1 = L + 18.0
            c = pick(r, K.MONK_STONE, 1, 0.04)[0]
            mid = a + u * (s + s1) / 2 + out * 45.0
            A.box(mb("dressed", p), (mid[0], mid[1], (STUB - 10.0) / 2), (s1 - s - 4.0, 90.0, STUB + 10.0), c * 0.8, R=Rm)
            A.box(mb("dark", p), (mid[0], mid[1], STUB + 0.5), (s1 - s - 6.0, 86.0, 3.0), c * 0.42 * np.array([1.04, 1.0, 0.97]), R=Rm)
            s = s1


# --------------------------------------------------------------------------- what the light alone sees
def build_shell():
    """The lid, the sawn-away walls, the rock over the passage, and round everything a box with ONE hole: the sun comes in
    at the slot and nowhere else. Returns the hole (for the report)."""
    sh = S.mb("vc", 0, camera=False)
    c = hexc("#3a3632")
    lid = WALL_TOP - 2.0                                        # under the walls' tops: they stand through it
    sh.add([(BOX_W, -3500.0, lid), (2600.0, -3500.0, lid), (2600.0, 1500.0, lid), (BOX_W, 1500.0, lid)], c, quads=[(0, 1, 2, 3)])
    mouth, _back = slot_geometry()
    t = (WEST - BOX_W) / SUN_DIR[0]
    hole = mouth - SUN_DIR * t                                  # the mouth carried back up the light to the box's west side
    K.sun_screen(sh, ("x", BOX_W), (-3500.0, -60.0), (1500.0, lid), hole=(float(hole[0][1]), float(hole[0][2]), float(hole[2][1]), float(hole[2][2])))
    K.sun_screen(sh, ("n", -3500.0), (BOX_W, -60.0), (2600.0, lid))
    K.sun_screen(sh, ("x", 2600.0), (-3500.0, -60.0), (1500.0, lid))
    K.sun_screen(sh, ("n", 1500.0), (BOX_W, -60.0), (2600.0, lid))
    # the walls that are sawn away, whole: along the stub's outer line, from the stub's top up
    line = [(BOX_W, PASS[0] - 100.0), (WEST, PASS[0] - 100.0), (-960.0, PASS[0] - 100.0), (-960.0, -1473.0), (-879.0, -1773.0), (-800.0, -1832.0),
            (810.0, -1832.0), (885.0, -1772.0), (975.0, -1420.0), (992.0, -1000.0), (EAST + DEPTH + 30.0, -1000.0)]
    if ARGS["cutlit"] > 0:
        # THE EAST WALL'S SLANTED CUT IS LIT FROM OUTSIDE (the second polish pass). Along x 975-992 the line stood on the
        # wall's cut, so OutEast never reached the part of it the camera sees (x 900 to 975): that strip took the room's
        # cool light alone and came out a navy slab down the picture's right edge. Here the room is closed at the wall's
        # inner face instead, from the cut up to the lid, and the whole cut is outside, lit warm like the other sawn rock
        line = line[:8] + [(975.0, -1420.0), (EAST, -1420.0)]
        ns = np.linspace(-1420.0, -1000.0, 43)
        hs = ramp(ns) - 1.0
        for k in range(len(ns) - 1):
            sh.add([(EAST, ns[k], hs[k]), (EAST, ns[k + 1], hs[k + 1]), (EAST, ns[k + 1], lid), (EAST, ns[k], lid)], c, quads=[(0, 1, 2, 3)])
        sh.add([(EAST, -1000.0, STUB), (EAST + DEPTH + 30.0, -1000.0, STUB), (EAST + DEPTH + 30.0, -1000.0, lid), (EAST, -1000.0, lid)], c,
               quads=[(0, 1, 2, 3)])
    for a, b in zip(line[:-1], line[1:]):
        sh.add([(a[0], a[1], STUB), (b[0], b[1], STUB), (b[0], b[1], lid), (a[0], a[1], lid)], c, quads=[(0, 1, 2, 3)])
    # the rock over the passage: its ceiling, and the hall's west wall over the passage's mouth
    sh.add([(BOX_W, PASS[0] - 100.0, PASS_H), (WEST, PASS[0] - 100.0, PASS_H), (WEST, PASS[1], PASS_H), (BOX_W, PASS[1], PASS_H)], c, quads=[(0, 1, 2, 3)])
    sh.add([(WEST, PASS[0] - 100.0, PASS_H), (WEST, PASS[1], PASS_H), (WEST, PASS[1], lid), (WEST, PASS[0] - 100.0, lid)], c, quads=[(0, 1, 2, 3)])
    # behind the alcoves and the walls (rock): the back, the east and the west, so no light comes round a wall's end
    sh.add([(WEST - 300.0, BACK + DEPTH + 30.0, -60.0), (EAST + 300.0, BACK + DEPTH + 30.0, -60.0), (EAST + 300.0, BACK + DEPTH + 30.0, lid),
            (WEST - 300.0, BACK + DEPTH + 30.0, lid)], c, quads=[(0, 1, 2, 3)])
    sh.add([(EAST + DEPTH + 30.0, -1000.0, -60.0), (EAST + DEPTH + 30.0, BACK + DEPTH + 30.0, -60.0), (EAST + DEPTH + 30.0, BACK + DEPTH + 30.0, lid),
            (EAST + DEPTH + 30.0, -1000.0, lid)], c, quads=[(0, 1, 2, 3)])
    sh.add([(WEST - DEPTH - 30.0, PASS[1] + 2.0, PASS_H), (WEST - DEPTH - 30.0, BACK + DEPTH + 30.0, PASS_H), (WEST - DEPTH - 30.0, BACK + DEPTH + 30.0, lid),
            (WEST - DEPTH - 30.0, PASS[1] + 2.0, lid)], c, quads=[(0, 1, 2, 3)])
    return hole


def down_light(name, at, size, power, colour, aim=(0.0, 0.0, -1.0), size_y=None):
    """A soft light the camera does not see, shining ``aim``: ``size`` square, or ``size`` wide by ``size_y``."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.size = power, colour, size * B.SCALE
    if size_y is not None:
        ld.shape, ld.size_y = "RECTANGLE", size_y * B.SCALE
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * B.SCALE for v in at)
    ob.rotation_euler = Vector(tuple(-np.asarray(aim, float))).to_track_quat("Z", "Y").to_euler()
    ob.visible_camera = False
    S.sc.collection.objects.link(ob)
    return ob


def top_light(name, at, power, colour, angle, blend=0.7, radius=450.0, aim=(0.0, 0.0, -1.0)):
    """A soft cone of light the camera does not see, shining ``aim`` (straight down by default). ``angle`` its full cone
    in degrees; ``radius`` the source's size (its shadows are soft that wide); its edge fades over ``blend``.
    The room's own level on its floor and the feet of its walls is one, wide, from under the lid: its edge climbs the walls
    and fades, so the walls are darker upward, which is what a dim hall is. A post's lamp is one, small and aimed down
    and out: its pool lies on the flags in front of the post and none of it goes up the post."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color, ld.spot_size, ld.spot_blend, ld.shadow_soft_size = power, colour, math.radians(angle), blend, radius * B.SCALE
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * B.SCALE for v in at)
    ob.rotation_euler = Vector(tuple(-np.asarray(aim, float))).to_track_quat("Z", "Y").to_euler()
    ob.visible_camera = False
    S.sc.collection.objects.link(ob)
    return ob


def build_lights(flames):
    K.sunlight(S, energy=5.8 * ARGS["sun"], lift=SUN_LIFT)
    fill, outl = ARGS["fill"], ARGS["out"]
    cool = (0.36, 0.60, 1.0)                                   # the monks' stone is a warm grey: the room's light makes it blue
    # the room's own level. On the floor and the walls' feet: a wide soft cone from under the lid (its edge is 640 up the
    # back wall and 680 up the side walls). On the walls: a weak light the size of the missing front wall's lower half
    fills = [top_light("FillTop", (0.0, -350.0, 1700.0), 2400.0 * ARGS["top"] * fill, cool, 84.0),
             down_light("FillRoom", (0.0, FRONT + 6.0, 800.0), 1700.0, 620.0 * ARGS["front"] * fill, cool, aim=(0.0, 0.906, -0.423), size_y=700.0)]
    # what the floor throws back up the walls: a light the floor's size just over it, shining UP. It lights no floor; the
    # walls' feet take most of it and their tops little, and the arches' soffits and the trough's underside their share
    fills.append(down_light("Bounce", (0.0, -575.0, 150.0), 1700.0, 180.0 * ARGS["bounce"] * fill, cool, aim=(0.0, 0.0, 1.0), size_y=2300.0))
    if ARGS["spec"] > 0:
        # THE ROOM'S OWN LEVEL CASTS NO SHINE (the stronger pass). The cone from under the lid stood in the wet flags as one
        # broad pale sheen over the floor's middle, the lightest part of the floor, from a source nobody can see. These
        # three lights are the room's dim air, not things in it: no glossy ray sees them, so the wet flags hold only what
        # the viewer can see shine: the flames, the lit niches, the shaft's patch, the passage's daylight
        for ob in fills:
            ob.visible_glossy = False
    # the Cloister's daylight, along the passage and in at its mouth
    K.arch_light(S, "Cloister", (FAR_W + 10.0, (PASS[0] + PASS[1]) / 2, 400.0), (1.0, 0.0), 380.0, 700.0, power=170.0 * ARGS["door"], colour=(1.0, 0.95, 0.86), back=0.0)
    # what the basin throws back at the wheel: the shaft lands 500 in front of it
    K.arch_light(S, "FillWheel", (0.0, 190.0, 760.0), (0.0, 1.0), 560.0, 300.0, power=8.0 * ARGS["wheel"], colour=(0.84, 0.9, 1.0), back=0.0)
    # the sawn rock: lit by itself, warm-neutral, so that it is a cut surface (not a black hole, not part of the room)
    warm = (1.0, 0.95, 0.88)
    down_light("OutFront", (0.0, -2650.0, 1500.0), 2400.0, 1200.0 * outl, warm, size_y=1500.0)       # (all of it south of the room's front)
    down_light("OutWest", (-1330.0, -1250.0, 1400.0), 700.0, 300.0 * outl, warm)
    down_light("OutEast", (1500.0, -1500.0, 1500.0), 800.0, 390.0 * outl, warm, aim=(-0.4, 0.5, -1.0))
    K.arch_light(S, "OutSection", (-1180.0, PASS[0] - 60.0, 1290.0), (0.0, 1.0), 600.0, 760.0, power=120.0 * outl, colour=warm, back=0.0)
    if ARGS["cutlit"] > 0:
        # the east wall's slanted cut (the second polish pass): outside the room since build_shell closes it at the wall's
        # inner face. A tall thin light standing just north of the cut's foot, inside that closing, shining north up the
        # cut: the cut faces south, so it takes it, and the sawn top south of the room (behind the light) takes none
        K.arch_light(S, "OutCut", (942.0, -1416.0, 950.0), (0.0, 1.0), 80.0, 1500.0, power=60.0 * outl * ARGS["cut"], colour=warm, back=0.0)
    if LAMPS:
        for (name, f, off, _foot) in flames:
            post = name.startswith("post")
            # (the light stands 70 to 100 off its flame, in the open: at the flame itself the niche's own stone, a hand away,
            # took a hundred times the light of the floor under it and came out white)
            # A POST'S LAMP SHINES DOWN AND OUT (a cone): as a point it lit the post's own face from its foot up, which is the
            # warm light on walls from below that the brief leaves out. The niche's own stone is lit by the flame itself.
            if post:
                top_light("Lamp_" + name, tuple(np.asarray(f, float) + off), 230.0 * ARGS["lamp"] * ARGS["post"], (1.0, 0.55, 0.22), 130.0, blend=0.8, radius=30.0,
                          aim=(0.0, -0.55, -0.83))
            else:
                S.point("Lamp_" + name, tuple(np.asarray(f, float) + off), colour=(1.0, 0.55, 0.22), power=100.0 * ARGS["lamp"], radius=0.3)


def main():
    back, west, east = build_walls()        # first: its damp tints what is in the stone's batch by then, and nothing else should be
    build_floor()
    flames = build_alcoves(back, west, east)
    build_carving()
    build_shrine()
    flames += build_post_lamps()
    if ARGS["soot"] > 0:
        soot(flames)
    mouth, slot_back = build_slot()
    build_sawn(slot_back)
    hole = build_shell()
    MATS = K.materials()
    MATS.update(K.interior_materials())
    MATS.update(K.rain_materials(mirror=0.45, glow=ARGS["glow"]))
    # THIS ROOM'S FLAMES SHINE A THIRD AS HARD as the kit's (2.2 against 6): a lamp in a niche lights the niche's own stone
    # from a hand away, and at 6 every niche in this dim hall was a white oven with a yellow dot in it. At 2.2 the flame
    # is orange-yellow and the stone round it warm. (The scene's own material under the kit's name: the kit is untouched.)
    MATS["flame"] = A.mat_vc_emit(B, "flame", 2.2 * ARGS["flame"])
    # THE STRONGER PASS: the wet flags shine harder (``--wet``, their roughness where wettest; the kit's 0.14), so what is
    # bright in the room stands in them; the drops the shaft crosses glow as the sun lights them (``--sundrop``)
    MATS["wetstone"] = K.mat_wet_stone(wet=ARGS["wet"])
    MATS["drop_sun"] = K.mat_drop("drop_sun", glow=1.6 * ARGS["glow"])
    if ARGS["sundrop"] > 0:
        MATS["drop"] = mat_drop_shade(glow=ARGS["shadow"] * ARGS["glow"])     # the eleven columns out of the sun: dimmer
    weather.age(MATS, moss=0.5, lichen=0.3)
    K.build(MBS, MATS)
    build_lights(flames)
    # THE SHAFT: a layer (art.py shaft draws it from this), and a body of light that only reflections see
    # THE SHAFT IS TWO LAYERS. East of canvas column 122 it is at the depth of the floor just south of the drip line: a
    # walker at the basin's south rim covers it, one behind the basin is seen through it. West of that it passes IN FRONT
    # of the west post, 400 to 680 up it, where the post's depth slices are nearer the camera than that floor spot (the
    # first walk: the game drew the post over the shaft, canvas columns 100 to 119): that strip is at the depth of the
    # floor 450 south of the post's middle. The post's slices there are at depths 1575 to 1608 (hg_rainhall.scene.toml:
    # a layer's z is 0.2505 times the distance along the camera's forward axis, plus 541); the floor at z -300 is 1601,
    # and the second walk still had the post over the shaft; z -450 is 1567. No walker south of there reaches the strip
    # on the screen (its lowest row is 180, and a walker's head at z -300 is at row 181 or lower).
    # (``--beam``: the stronger pass's 1.35 times the first pass's 0.25, now that the drops in it shine: 88 levels at its median,
    # 117 at most, and the west post keeps its joints and its blue under it; no render: a dry run rewrites shafts.json)
    spec = K.shaft_spec(mouth, SUN_DIR, length=1300.0, gain=0.25 * ARGS["beam"], ref=60.0, edge=20.0, fade=50.0, streak=0.55, foot=(-300.0, -130.0),
                        strips={"shaft_w": {"cols": (0, 122), "foot": (-560.0, -450.0)}}, seed=7)
    (S.room.out / "shafts.json").write_text(json.dumps({"shaft": spec}, indent=1), encoding="utf-8")
    if ARGS["mirror"] > 0:
        K.shaft_mirror(spec, K.mat_beam(), gain=0.3 * ARGS["mirror"])
    # the ten lamps: each one's flame (the mask is cut round it and round the floor under it), its reach, and the floor spot
    # that gives its layer its depth. An alcove holds its lamp's light, so the layer lies at the alcove's mouth (a walker
    # in front of the alcove covers it); a post's lamp lights the post, the basin's end and the flags, all of them nearer
    # than the post's middle, so its layer lies south of the post
    lights = {}
    for (name, f, _off, foot) in flames:
        post = name.startswith("post")
        at = [float(f[0]), float(f[1]) - 160.0, float(f[2])] if post else [float(v) for v in f]      # a post's pool lies 200 south of its flame
        reach = [270.0, 460.0] if post else [190.0, 320.0]
        if name == "alcove_b0":              # (the scale pass) the two back recesses are 580 deep now, and their lamps light all of it: the
            reach = [300.0, 520.0]           # bowl on b0's sill as far as the pallet's head; the niche at b2's far end as far as its foot
        elif name == "alcove_b2":
            at, reach = [at[0], BACK + 300.0, at[2] - 60.0], [330.0, 470.0]
        lights[name] = {"at": at, "reach": reach, "foot": [float(foot[0]), float(foot[1])]}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    print("SLOT: the hole in the box at n %.0f..%.0f, up %.0f..%.0f" % (hole[0][1], hole[2][1], hole[0][2], hole[2][2]))
    S.sc.cycles.transparent_max_bounces = 16
    S.render()


main()
