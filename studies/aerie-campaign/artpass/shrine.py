"""HG_SHRINE (31706) -- the Offering Shrine, the ART PASS: the middle of the path and of the story.

    py studies/aerie-campaign/artpass/art.py render --room shrine [--spp 160] [--res 100]         (the lamp lit)
    py studies/aerie-campaign/artpass/art.py render --room shrine --tag unlit -- --lamps 0        (the lamp out: the plate)
    py studies/aerie-campaign/artpass/art.py dry    --room shrine --scale 4 --npz                 (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room shrine --walk 14                       (what the game shows from where)

Same camera (out/shrine/cam.json: "ext", pitch 28, 384 x 448; the game shows 224 rows of it), same ground plan
(plans/shrine.py: the saddle at 400, the Windpipe's shelf at 0, the flight, the cleft, both doors, the four look-at
spots, the three markers, the two anchor posts as front pieces 10 and 11). Only the picture changes.

ONE GORGE, TWO ROOMS. The gorge is artpass/gorge.py, which the Watch Steps' scene calls too: all the ROCK of both
sides (the lips, the massif with the shrine's niche, the far wall, rim, ledge and bank), the saddle's and the shelf's
floors, the bridge's parts on both sides, the deserters' winch, cables and basket, and the Mist. THIS FILE is what only
this room has: the flight, the cleft, the shrine and what is left at it, the flags, the lamp, the light.

THE GAME'S WINDOW (``art.py window``; the README has the table). The canvas is narrower than the window, so every
column is always shown; of the rows the game shows 224, following the walker:
  - from the saddle (arrival 0: rows 74 to 297; the three markers 76 to 316) one frame holds the shrine whole, the
    posts, the stub, the pulley and the top of the hanging deck, the far post and the winch: so THE SHRINE'S ROOF ENDS
    663 OVER THE SADDLE (canvas row 107; the blockout's stood to row 57 and was cut from every marker), the flag pole
    is 900, and the niche's roof (row 84) is the highest thing that matters
  - the lower shelf, the cleft and the basket are seen whole only from the shelf (rows 144 to 424) and the prow
  - a player at the offerings spot stands in front of the shrine's middle (he covers canvas columns 120 to 137 up to
    row 122): the bell hangs WEST of the middle and the lamp, the sacks and the jars lie EAST of it

THE SUN (gorge.py's header has the gorge's; ``gorge.SUN_LIFT``, the same in both rooms):
  - the saddle is in the sun to its last corner: the massif behind it looks south (lit at a rake) and, west of the
    niche, south-south-east; no wall of this room looks east over the floor
  - THE NICHE is dark by its own shape: 440 deep under a bed 850 over its floor, and the rays fall 2.6 for each unit
    they go in under a south-facing lip. The shrine stands in front of its mouth, in the sun, light against it
  - under the shrine's roof the east and back part of the plinth is in the roof's own shadow (it is thrown 230 east
    and 125 north there): the lamp stands in that, the sacks and the jars in the sun along the plinth's front
  - THE LOWER SHELF IS NOT IN THE SADDLE'S SHADOW (the brief asks for it): the face over it looks south-east, the sun
    travels east-north-east, and the face shades only a strip 80 to 105 wide along its own foot. The cleft is: its
    west wall shades the whole of its floor

THE STRONGER PASS (one final: the plate; the lamps-on render beside it at 48 samples, as before). Every face of the
gorge in this picture takes ``SlabBeds`` (the Watch Steps', copied) on a mesh of 9 through gorge.py's defaulted
``faces=``/``hang``/``high_face``: the same beds at the same heights, square faces and dark partings, where the massif,
the prow and both hanging faces read in the game as rounded rolls. The Mist in swells through ``gorge.mist(sea=)`` (the
Long Ledge's and Flag Stair's settings). A wisp was tried twice and left off (``--wisp 1``). ``--slab 0 --form 0`` gives
back the fourth pass's picture.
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
import gorge as GG  # noqa: E402  -- the gorge this room shares with the Watch Steps

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

ARGS = {"flags": 1.0, "cloud": 1.0, "fill": 1.0, "mist": 0.0, "sun": 0.0, "lamps": 1.0, "lamp": 1.0, "sky": 1.0, "lime": 1.0,
        # the stronger pass (0 gives back the fourth pass's): every face of the gorge in square slabs, the Mist in swells
        "slab": 1.0, "hard": 1.0, "form": 1.0,
        # the wisp: two tests drew it and both read as a small pale figure in the gorge, so it is off (``--wisp 1`` draws it)
        "wisp": 0.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

BATTLE = "--battle" in sys.argv     # Commander Eisenhild's battle map (eisenhild_arena.py): the scene SAVED, not rendered
# THE ARENA'S TWO SCALES (measured on the stock game's battles, README "Commander Eisenhild's arena"): stock keeps people
# at their field size, makes the FLOOR as roomy as the fight needs and leaves what a person uses near a person's size.
# The ground goes in at GROUND_SCALE; what the monks made is first shrunk about its own foot, to come out at PROP_SCALE
GROUND_SCALE, PROP_SCALE = 2.7, 1.5

S = BB.Stage("shrine")
PLN = S.room.plan()                 # the plan module
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
HS, H0 = GG.HS, GG.H_SHELF          # the saddle 400, the shelf 0
LAMPS = ARGS["lamps"] > 0
MIST_VALUE = ARGS["mist"] or GG.MIST_VALUE
SUN_LIFT = ARGS["sun"] or GG.SUN_LIFT
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = (float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el))     # the way this room's sunlight travels
F = PLN.F
WX, WN = float(GG.WIDER[0]), float(GG.WIDER[1])       # how much further off the far side is drawn than the plans' shift has it
MBS = {}
SPAN, SPAN_MATS = "_span", ("rope", "paint", "wood", "metal", "cloth")    # the cableway's spans and basket (gorge.rigging's span_tag)


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def shrunk(anchor, build):
    """Run ``build``; in the battle's scene everything it adds is shrunk about ``anchor`` to PROP_SCALE."""
    if not BATTLE:
        return build()
    had = {k: len(m.V) for k, m in MBS.items()}
    got = build()
    at, q = np.asarray(anchor, float), PROP_SCALE / GROUND_SCALE
    for k, m in MBS.items():
        for i in range(had.get(k, 0), len(m.V)):
            m.V[i] = at + (m.V[i] - at) * q
    return got


G = GG.Gorge(mb, view="shrine", pieces={"post_s": PIECE["post_s"], "post_n": PIECE["post_n"]})

_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def canvas(x, n, up):
    """World points -> (canvas column, canvas row), in game pixels (the room's own camera)."""
    rel = np.stack([np.asarray(x, float) - _POS[0], np.asarray(up, float) - _POS[1], np.asarray(n, float) - _POS[2]], -1)
    t = rel @ _FW
    return S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t, S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t


def where(name, p):
    c, r = canvas(p[0], p[1], p[2])
    print(f"AT {name}: ({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}) -> column {float(c):.0f}, row {float(r):.0f}")


# --------------------------------------------------------------------------- the stronger pass: the rock in square slabs
# In the game every face of this side read as ROUNDED ROLLS (the massif behind the shrine a stack of pale pillows, the
# prow's face round the pulley big rounded lumps, the hanging faces under both lips bands of rolls): under
# kit.gale_strata's beds is the village's profile, each bed leaning back, undercut over its lower quarter and worn round
# on top. The Watch Steps' ``SlabBeds`` (the Roost's, copied there and here, not imported) keeps the same beds, joints,
# proud beds, flutes, master joints and profile (the niche) at the same heights and makes each bed a square face with a
# narrow dark parting at its foot, on a mesh of 9 (at 18 a parting is a gradient 36 high). The far lip and the high wall
# take exactly what the Watch Steps gives its own (``hang``, ``high_face``), so the two rooms draw that rock alike.
class HardBeds(K.GaleStrata):
    """THIN BEDS ARE HARD (the Roost's ``HardBeds``, as the Watch Steps copied it). The village's bed has a foot weathered
    back by 42 to 80, a top worn round by 18 and a swell of 30 across it; this takes ``ARGS["hard"]`` of those back out.
    The same beds at the same heights as ``kit.gale_strata`` gives for the same stream."""

    def offset(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = super().offset(X, H)
        w = ARGS["hard"]
        if w <= 0:
            return o
        k, p = self.bed(X, H)
        ledge = np.maximum(self.ledge_floor + 0.9 * B.fbm(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + w * 0.67 * np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - K.smooth(p / 0.24))
        o = o + w * 18.0 * K.smooth((p - 0.82) / 0.18)
        return o - w * 0.75 * 30.0 * (B.fbm(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5)


class SlabBeds(HardBeds):
    """SQUARE SLABS (the Roost's ``SlabBeds``, as the Watch Steps copied it): each bed a square face, a narrow dark
    parting ``notch`` high and ``cut`` deep at its foot, a small ``bevel`` at its top, less ``rough``; a proud bed keeps
    its proud with a square top. The same beds, joints, proud beds, flutes, cracks and profile at the same heights
    (nothing more is drawn from any stream). ``slab 0`` gives the hard beds back."""
    notch, cut, bevel, rough = 12.0, 34.0, 5.0, 9.0

    def offset(self, X, H):
        if ARGS["slab"] <= 0 or ARGS["hard"] <= 0:
            return super().offset(X, H)
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = K.GaleStrata.offset(self, X, H)
        k, p = self.bed(X, H)
        fb, sm_ = B.fbm, K.smooth
        ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm_(p / 0.24))
        o = o + 18.0 * sm_((p - 0.82) / 0.18)
        o = o - 26.0 * (1.0 - self.sheer) * (0.5 - p)
        sw = fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5
        o = o - 30.0 * sw + self.rough * sw
        if self.proud.any():
            pr = self.proud[k] * self._there(X, k) * sm_(p / 0.07)
            o = o + pr * 0.45 * (sm_((p - 0.6) / 0.4) - sm_((p - 0.9) / 0.1))
        th = (self.beds[k + 1] - self.beds[k])
        return o - self.cut * (1 - sm_(p * th / self.notch)) - self.bevel * sm_((p - 0.9) / 0.1)


SLAB = ARGS["slab"] > 0
HARD = dict(beds=SlabBeds, step=9.0)
# THE MIST IN SWELLS (the stronger pass): the open sea and the gorge's floor were one flat lavender field in the game's
# frames (puffs 520 and 230, crease 0.2, top 0.05, form 0.2, calm for 150 round every foot in the open). The Long Ledge's
# and the Flag Stair's settings: calm for less, deeper swells (the level lowered so it meets the rock where it did), the
# puffs' sunward tops and lee creases stronger and larger. The gorge's own Mist reads its tones from the same surface
SEA = dict(crease=0.65, top=0.4, form=0.85, puff=(650.0, 260.0), swell=170.0, foot=70.0) if ARGS["form"] > 0 else None


# --------------------------------------------------------------------------- the shrine
SX, SN = float(PLN.SHRINE[0]), GG.SHRINE_N                      # the shrine's middle: the plan's, its north 2 nearer (the roof's front edge stays inside the plan's cut)
HALF = GG.SHRINE_HALF


def build_shrine():
    """THE SHRINE (the brief, item 3): the monks' cairn under a small Burmecian roof on four posts (kit.roofed_shrine:
    the Cloister's bell-frame roof on four legs, the same tile and the same keel), BELL 9 hung from the roof's front
    beam with its clapper tied, and on the plinth what was left by people who cannot show their faces: two grain
    sacks, each with a scraped patch where the army's stamp was; two oil jars sealed with wax; a basket of grain; the
    lamp, left lit, in the roof's own shade. One thistle at the plinth's foot."""
    rng = np.random.default_rng(317063)
    # (the scale pass: the roof, the cairn, the bell and every offering a third larger: a grain sack comes to a person's
    # hip and the eave to the hat. gorge.shrine_roof: the Watch Steps draws the same one across the gorge)
    sh = G.shrine_roof(rng)
    at = sh["at"]
    # bell 9, the farthest bell: from the front beam, west of the middle; its clapper tied back to the south-west post
    bs = sh["beam"]["s"]
    hang = np.array([SX - 176.0, bs[0][1], sh["eave"] - 2.0])
    K.timber(mb("wood"), [hang + UP * 30.0, hang - UP * 14.0], 12.0, 12.0, pick(rng, K.POLE, 1, 0.05)[0] * 0.8, rng=rng)
    lip = K.bell(mb, rng, hang - UP * 12.0, mouth=236.0, tie_to=sh["posts"][0] + UP * 150.0)
    where("bell 9's lip", lip)
    # THE OFFERINGS, east of the middle (a player at the look-at spot stands in front of the middle), along the plinth's
    # sunlit front: the sacks' scraped faces to the camera
    s1 = K.grain_sack(mb, rng, at(112.0, -106.0), size=(156.0, 112.0, 204.0), yaw=0.12, patch=(0.52, 0.32))
    K.grain_sack(mb, rng, at(254.0, -98.0), size=(150.0, 110.0, 194.0), yaw=-0.2, patch=(0.5, 0.3))
    # (no jar stands between the lamp and the camera: the pair's first test had the taller jar in front of the flame, and
    # the two renders' depth did not differ anywhere: a lamp nobody could see)
    K.sealed_jar(mb, rng, at(12.0, -136.0), h=172.0)
    K.sealed_jar(mb, rng, at(292.0, 10.0), h=205.0)
    K.basket(mb, rng, tuple(at(-268.0, -66.0)), h=112.0, r=74.0, full=hexc(K.GRAIN))
    where("the first sack", s1)
    # the lamp: on a flat stone at the cairn's east side, in the roof's shade. Its flame has a random stream of its own
    base = at(186.0, 104.0)
    K.stones(mb("dressed"), [base + UP * 74.0], [(118.0, 100.0, 148.0)], [0.2], pick(rng, K.MONK_STONE, 1, 0.04) * 0.95, rng, chip=0.14)
    flame = K.bowl_lamp(mb, np.random.default_rng(3170631), tuple(base + UP * 148.0), r=44.0, lit=LAMPS)
    where("the lamp's flame", flame)
    where("the roof's tip", sh["tip"])
    # the one thistle, at the plinth's front foot, west end (inside the plan's cut; clear of a player at the look-at spot)
    K.thistles(mb, np.random.default_rng(3170632), [(SX - 306.0, SN - HALF[1] - 8.0, HS - 4.0)], size=(200.0, 235.0))
    return sh, flame, base


# --------------------------------------------------------------------------- the flags
def build_flags(sh):
    """THE FLAGS (the brief, item 4): a pole on the ledge at the cliff's foot west of the shrine, a line from its top
    down to the shrine's roof, and a line from the roof up to a peg in the cliff over the niche: both belly east, toward
    the gorge, and both hang in front of the niche's dark. No red."""
    rng = np.random.default_rng(317064)
    px, pn = PLN.FLAGPOLE
    pole = K.post(mb, rng, (px, pn, HS - 14.0), 960.0, r=(24.0, 13.0), lean=(10.0, 0.0))
    tip = sh["point"] + UP * 6.0
    # a line that runs east-west shows its flags to this camera only when they stream level (ARTPASS.md)
    K.flag_line(mb, rng, pole["top"] - UP * 30.0, tip, sag=0.07, belly=0.06, flag=96.0, gap=136.0, swing=(80.0, 100.0))
    if BATTLE:                      # (the pole and its line are shrunk with the shrine: the peg in the cliff is not)
        return
    massif = G.faces["massif"]
    peg, _n = GG.on_face(massif, -250.0, GG.BACK_N, 1400.0, out=6.0)
    B.tube(mb("wood"), [peg - np.array([0.0, -30.0, 0.0]), peg + np.array([0.0, -26.0, 6.0])], 7.0, pick(rng, K.POLE, 1, 0.05)[0] * 0.8, sides=5, rng=rng)
    K.flag_line(mb, rng, tip, peg + np.array([0.0, -24.0, 4.0]), sag=0.08, belly=0.07, flag=96.0, gap=132.0, swing=(55.0, 80.0))
    K.blue_rag(mb, rng, pole["at"](560.0), length=190.0, width=36.0)
    where("the flag pole's top", pole["top"])


# --------------------------------------------------------------------------- small things
def build_things():
    rng = np.random.default_rng(317065)
    massif, near, far, se = (G.faces[k] for k in ("massif", "near", "far", "se"))
    # a blue rag on a stick at the cleft's mouth: on the rim of rock between the flight and the cleft
    # (front piece 12: it stands up beside the saddle, and whoever stands north of it is behind it)
    pr = PIECE["rag"]
    # (the scale pass: the stick stands on the brow's west foot, over the mouth it marks, and is shorter by as much)
    p = np.array([float(PLN.RAG[0]), float(PLN.RAG[1]), H0 + PLN.BROW_H + 100.0])
    # (410 tall: at 310 the rag flew against the cleft's black, blue on blue-black, and the grade left a dark red fringe
    # under it, the picture's only saturated red; from here it flies against the saddle's lit floor)
    B.tube(mb("wood", pr), [p - UP * 20, p + UP * 130 + (5.0, 2.0, 0.0), p + UP * 260 + (14.0, 6.0, 0.0)], [13.0, 11.0, 7.0], pick(rng, K.POLE, 1, 0.05)[0] * 0.9, sides=6, rng=rng)
    # (``flags 0``: the picture flags.py patches from, without the rag, all else the same)
    K.blue_rag(mb if ARGS["flags"] > 0 else lambda mat, piece=0: B.MB(), rng, p + UP * 240 + (13.0, 5.0, 0.0), length=200.0, width=38.0, piece=pr)
    K.stones(mb("rock", pr), [p + (-30.0, 12.0, 8.0), p + (26.0, -18.0, 6.0), p + (8.0, 30.0, 5.0)], [(64.0, 50.0, 34.0), (52.0, 44.0, 28.0), (44.0, 40.0, 24.0)], rng.uniform(0, 3, 3),
             pick(rng, K.LIME_BEDS, 3, 0.05), rng, chip=0.2)
    build_foot(rng, massif, near, far, se)


def build_foot(rng, massif, near, far, se):
    """What lies along the rock's own feet and ledges: the fallen blocks, the grit, the plants, the birds' lime."""
    # fallen blocks on the apron at the massif's foot west of the flag pole (the plan's floor ends short of the wall there)
    K.rubble(mb, rng, [(-1560.0, 190.0, HS - 8.0), (-1470.0, 250.0, HS - 8.0), (-1380.0, 300.0, HS - 8.0), (-1330.0, 232.0, HS - 8.0), (-1620.0, 130.0, HS - 8.0),
                       (-960.0, 440.0, HS - 8.0), (-210.0, 436.0, HS - 8.0), (-90.0, 444.0, HS - 8.0)], size=(34.0, 82.0))
    # grit along the massif's foot and the face's
    m = (massif.line[:, 0] > -1700.0) & (massif.line[:, 1] < 500.0) & ((massif.line[:, 0] < GG.NICHE[0] - 40.0) | (massif.line[:, 0] > GG.NICHE[1] + 40.0))
    pts = [massif.at(s, HS, out=10.0)[0] for s in massif.s[m][::3]]
    K.grit(mb, rng, [(q[0], q[1], HS - 14.0) for q in pts], width=54.0, per=0.085, size=(4.0, 15.0))
    # waxy plants in the joints (STYLE.md: the path's plant), none on a floor
    for (face, x, n, h, size, spike) in ((massif, -1420.0, 300.0, HS + 330.0, 60.0, 130.0), (massif, -60.0, GG.BACK_N, HS + 420.0, 54.0, 0.0),
                                         (se, float(F(880.0)[0]), float(F(880.0)[1]), 250.0, 50.0, 110.0), (far, 960.0 + WX, -700.0 + WN, 330.0, 56.0, 0.0),
                                         (near, 0.0, -1960.0, -170.0, 52.0, 0.0)):
        q, nn = GG.on_face(face, x, n, h)
        K.waxy_rosette(mb, rng, q, nn + UP * 0.45, size=size, spike=spike)
    # WHAT THE BIRDS LEAVE (the brief, item 6: white streaks on a ledge of the far wall): where the far wall is in the
    # massif's shadow, north of the bridge line (white on sunlit limestone does not show)
    if ARGS["lime"] > 0:
        for (x, n, h) in ((830.0, 1050.0, 330.0), (790.0, 1350.0, 60.0), (760.0, 1700.0, 180.0)):
            # a splashed crust under the perch (overlapping lumps, kit.pads), then two or three thin dribbles out of it,
            # each from its own height: nine to thirteen broad strips hung in a row from the lip (the second polish pass)
            # read in the game as a curtain over the bed's nose
            s = GG.s_near(far, x + WX, n + WN)
            m = int(rng.integers(24, 31))
            crust = [far.at(s + rng.normal(0.0, 44.0), h - abs(rng.normal(0.0, 55.0)), out=6.0) for _ in range(m)]
            K.pads(mb("lime"), [q for q, _ in crust], rng.uniform(30.0, 58.0, m), 3.0, crust[0][1], hexc(K.BIRD_LIME) * rng.uniform(0.9, 1.0, (m, 1)), rng,
                   lump=0.45, rings=3, segs=7)
            for _ in range(int(rng.integers(2, 4))):      # each dribble on its own, apart, from its own height
                K.bird_lime(mb, rng, far, s + rng.uniform(-120.0, 120.0), h - rng.uniform(20.0, 110.0), spread=1.0, count=(1, 1), length=(200.0, 440.0),
                            width=(18.0, 32.0), out=8.5, mat="lime")


# --------------------------------------------------------------------------- the wisp (the stronger pass)
def build_wisp():
    """A WISP RISING (the brief, item 6; the stronger pass): vapour the wind lifts up the gorge's windward wall, north
    of the bridge line where that wall is in the massif's shadow and has gone dark and blue with depth. Not a plume
    (``gorge.mist(wisp=True)``, the first finals' try, stood in the gorge as a white figure): THIN (90 across at its
    foot), climbing on a slant with the wind's north (the wall runs north, so on the picture it leans), its foot the
    gorge's own deep Mist colour rising out of the Mist and its upper part the Mist's body colour, against dark rock
    only; its top well under the rows where the bird lime is. OFF (``--wisp 1`` draws it): on both full-size tests its
    foot was lost in the channel's Mist and its upper part read as a small pale figure standing in the gorge."""
    if ARGS["wisp"] <= 0:
        return
    far = G.faces["far"]
    rng = np.random.default_rng(317066)
    a, _n = GG.on_face(far, 800.0 + WX, 1150.0 + WN, -1170.0, out=120.0)
    b, _n = GG.on_face(far, 760.0 + WX, 1950.0 + WN, -560.0, out=30.0)
    # (the first test, 90 across, 740 high and 370 north, was a pale upright column: a figure. Thinner, thin vapour all
    # but its foot, and drawn out north so it leans on the picture)
    steps = 16
    f = (np.arange(steps) + 0.5) / steps
    P = a + (b - a) * f[:, None] + rng.normal(0, 10.0, (steps, 3)) * np.array([1.0, 1.0, 0.0])
    w = 64.0 * (1.1 - 0.6 * f)
    dz = abs(b[2] - a[2]) / steps
    lo, hi = GG.GORGE_BODY * 1.04, K.col("mist") * MIST_VALUE * 0.95
    for k in range(steps):
        c = K.lerp(lo, hi, float(sm((f[k] - 0.05) / 0.45)))
        K.mist_wisps(mb, rng, [P[k]], size=(w[k], w[k]), shape=(1.0, 1.6, 1.3 * dz / w[k]), colour=c, mat="mist_wisp" if f[k] < 0.15 else "mist_thin")
    where("the wisp's foot", a)
    where("the wisp's top", b)


# --------------------------------------------------------------------------- the light
def build_lights(flame):
    K.sunlight(S, lift=SUN_LIFT)
    if ARGS["cloud"] > 0:
        # ONE cloud's shadow, on the far side: across the far bank's west face over the path and the gorge's east
        # wall north of the bridge line (both look west: the sun strikes them square, the brightest rock in the
        # picture), so the gorge between the prow and the far spur is the dark and the far post, the rim at the
        # bridge and the winch ledge stand in the sun
        K.cloud_shadow([(1050.0 + WX, 700.0 + WN, 500.0, 760.0, 820.0, 0.9 * ARGS["cloud"])], sun=SUN_DIR, edge=0.45, ragged=0.22)
    if ARGS["fill"] > 0:
        # the face over the shelf and the prow's south side look south-east, away from the sun: lit by the sky alone they
        # are a flat dark. The Mist below is a great pale floor: one soft light in its colour from out over it, low
        S.area("MistFill", (420.0, -2500.0, -700.0), 1500.0, colour=(0.84, 0.86, 1.0), power=2600.0 * ARGS["fill"], aim=(-0.55, 0.6, 0.58))
    if ARGS["sky"] > 0:
        # the gorge takes little sky: a weak blue light from high in it, looking down: blue-black, as the brief has it
        S.area("GorgeSky", (520.0 + WX / 2, 900.0 + WN / 2, 1900.0), 800.0, colour=(0.5, 0.62, 1.0), power=2600.0 * ARGS["sky"], aim=(0.0, 0.0, -1.0))
    if LAMPS:
        # the lamp's own light: warm and weak, a hand off its flame (at the flame the bowl's rim takes it all)
        S.point("Lamp_shrine", tuple(np.asarray(flame, float) + (-30.0, -40.0, 46.0)), colour=(1.0, 0.55, 0.22), power=40.0 * ARGS["lamp"], radius=0.3)


def fill_flight(p0, p1, z0, z1, half):
    """A solid wedge under a flight of cut steps, ``p0`` low to ``p1`` high: the rooms' cameras never see a flight from
    the side, the battle's do, and the sky stood between the treads."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d, L = K.unit(p1 - p0), float(np.linalg.norm(p1 - p0))
    side, t0 = np.array([d[1], -d[0]]) * (half - 6.0), 70.0 / (z1 - z0) * L
    prof = [(t0, z0 - 6.0), (L + 60.0, z0 - 6.0), (L + 60.0, z1 - 40.0), (L, z1 - 70.0)]      # (60 on under the landing)
    V = np.array([[*(p0 + d * t + side * k), z] for k in (1.0, -1.0) for t, z in prof])
    T, mid = [], V.mean(0)
    for t in [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)] + [q for a in range(4) for b in [(a + 1) % 4] for q in ((a, b, b + 4), (a, b + 4, a + 4))]:
        n = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
        T.append(t if n @ (V[list(t)].mean(0) - mid) > 0 else t[::-1])
    mb("dressed").add(V, K.col("rock_crack") * 1.25, tris=T)


def save_battle():
    """COMMANDER EISENHILD'S ARENA: the saddle whole (no flight, no cleft, no brow: they open the floor she is fought on),
    the gorge, the far side and the bridge's two ends, without the Mist (built for one camera; the arena draws its own),
    the deserters' cables or the winch. Saved for artpass/battle_bake.py."""
    import bpy
    G.near_rock(cuts=False, faces={k: HARD for k in ("near", "se", "massif")})
    G.far_rock(hang=HARD, high_face=HARD, faces={k: HARD for k in ("rim", "bank")})
    G.far_east(hang=HARD)                                     # (the room's camera never sees it; the battle's do)
    fill_flight(GG.STEPS[0], GG.STEPS[1], GG.H_RIM, GG.H_TOP, float(GG.WP.STEPS_HW))
    fill_flight(GG.WINCH_FLIGHT[1], GG.WINCH_FLIGHT[0], GG.H_LEDGE, GG.H_RIM, 130.0)
    shrunk((PLN.PROW_E, PLN.PROW_MID[1], HS), G.near_bridge)
    shrunk((GG.FAR_POST[0], GG.FAR_POST[1], GG.H_RIM), G.far_bridge)

    def court():
        sh, flame, _base = build_shrine()
        build_flags(sh)
        return flame
    foot = np.array([SX, SN, HS])
    flame = foot + (np.asarray(shrunk(foot, court), float) - foot) * PROP_SCALE / GROUND_SCALE
    build_foot(np.random.default_rng(317065), *(G.faces[k] for k in ("massif", "near", "far", "se")))
    MATS = GG.materials(K.materials(), MIST_VALUE)
    MATS["lime"] = MATS["whitewash"]
    K.NO_SHADOW = tuple(K.NO_SHADOW) + ("lime",)
    weather.age(MATS)
    K.build(MBS, MATS)
    build_lights(flame)
    S.build_meshes()
    out = S.room.out.parent / "eisenhild_battle"
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene_battle.blend"))
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"  {o.name}: {len(o.data.polygons)} faces")
    print("battle scene saved")


def main():
    if BATTLE:
        return save_battle()
    G.near_rock(faces={k: HARD for k in ("near", "se", "massif")} if SLAB else None)
    G.far_rock(hang=HARD if SLAB else None, high_face=HARD if SLAB else None, faces={k: HARD for k in ("rim", "bank")} if SLAB else None)
    G.near_bridge()
    G.far_bridge()
    G.rigging(span_tag=SPAN)
    G.mist(value=MIST_VALUE, sea=SEA)
    G.flight(piece=PIECE["pier"])
    brow = G.cleft(beds=SlabBeds if SLAB else None, piece=PIECE["brow"])
    where("the brow over the Windpipe's mouth", brow["mid"])
    sh, flame, base = build_shrine()
    build_flags(sh)
    build_things()
    if weather.ON:                                            # the seventh pass: grass and stones in the crack at the saddle's back wall
        weather.growth.along(K, mb, 3170601, G.faces["massif"], HS, every=105.0, grass=0.6, cushion=0.2, stone=0.2,
                             keep=lambda x, n: not (abs(x - SX) < 420.0 and n < SN + 60.0))
    build_wisp()
    for key in ("posts", "pulley", "far_post", "winch", "basket"):
        part = G.parts.get(key)
        if key == "posts":
            where("the south post's head", part[0]["head"])
            where("the north post's head", part[1]["head"])
        elif key == "pulley":
            where("the pulley's hub", part["hub"])
        elif key == "far_post":
            where("the far post's head", part["head"])
        elif key == "winch":
            where("the winch's head", part["hub"])
        elif key == "basket" and part is not None:
            where("the basket's spreader", part["spreader"][0])
    print("THE GAP: %.0f from the stub's end to the far lip (a person is %.0f); the bridge's span was %.0f" % (GG.gap()[0], K.PERSON, GG.gap()[1]))
    MATS = GG.materials(K.materials(), MIST_VALUE)
    # the birds' streaks are whitewash that throws no shadow: 8 off the face (so the beds' noses do not cut them), each
    # strip shaded the face beside it from the sky, and the pale strips with a dark line down each read as folded cloth
    MATS["lime"] = MATS["whitewash"]
    # the cables' spans and the basket throw no shadow either (the fourth polish): from the lower shelf the basket's
    # shadow was a navy block, and the cables' two dark lines, on the far ledge's sunlit foot under the winch
    for m in SPAN_MATS:
        MATS[m + SPAN] = MATS[m]
    K.NO_SHADOW = tuple(K.NO_SHADOW) + ("lime",) + tuple(m + SPAN for m in SPAN_MATS)
    weather.age(MATS)
    K.build(MBS, MATS)
    if ARGS["wisp"] > 0:
        S.sc.cycles.transparent_max_bounces = 32              # the wisp is lumps behind lumps (the stronger pass)
    build_lights(flame)
    # the lamp's layer: its flame, how far its pool reaches, and the floor spot that gives the layer its depth (the
    # plinth's front edge: the pool lies on the plinth and the cairn, behind anybody who can stand before the shrine)
    lights = {"shrine": {"at": [float(v) for v in flame], "reach": [200.0, 340.0], "foot": [SX + 120.0, SN - HALF[1] + 10.0]}} if flame is not None else {}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.render()


main()
