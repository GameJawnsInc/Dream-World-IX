"""HG_GATE (31710) -- Thistle Spur, the Spur Gate. The ground plan.

The end of the Gale Walk and the deserters' front door. The path comes up from the Watch Steps along the spur's south
flank and climbs onto its neck, where the deserters have shut the spur off with a palisade of their ship's timber: the
*Thistle*'s hull planks, riveted and painted, set upright in the rock and braced. Seen from the south (camera "ext",
pitch 28):

  - the PATH comes in off the left edge low on the flank (0; to_watch, arrival 1 just inside it, facing up toward the
    gate) and climbs north-east as a ramp, the rock of the Heights' shoulder rising on its left, the spur's south face
    falling away on its right, onto
  - the FORECOURT (300), the spur's neck: open ground before the palisade, the drop to the Mist along its front lip and
    its east lip, the shoulder rising along its west side. The sentry stands in it before the gate, to the right of the
    way in, facing the path;
  - the PALISADE across the back (front piece 10, standing on the line PZ), from the shoulder's rock in the west to the
    east lip, in bays between braced posts, the west bays on a dry-stone wall and the rest on a rubble footing (the
    epilogue's HG_GATE_E tears half of it down), and in it the GATE: two tall posts and a lintel beam, the two leaves standing open, swung in (front piece 11, so a later
    closed gate can be a layer of its own), the bar leaning against the palisade beside the east post. Through the gate
    the passage runs north into the camp (to_yard; arrival 2 just outside the gate, facing back down the path). The
    WATCH PLATFORM stands inside the palisade east of the gate, its deck and rail above the palisade's top. A torn-down
    Alexandrian crest leans face to the stone of the dry-stone wall near the palisade's west end.

(east, north) world units; north is into the picture, the camera is south. Camera "ext" (pitch 28): the forecourt
lies about canvas rows 190-300, the palisade's foot on row ~190 and its top on row ~125; the path climbs from the left
edge at row ~370 to row ~300.

The scene reads the shapes below through this module, so the picture and the walkmesh cannot drift apart. The Drill
Yard (G2, not built yet) is through the gate: its door back here lands on arrival 2.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("gate")
P.notes = [
    "Thistle Spur's gate: a palisade of the Thistle's hull planks across the spur's neck, a watch platform, a gate.",
    "The sentry panics at Steiner's armour on the first visit (the logic pass); later the hunters hold the gate.",
]

H_PATH, H_COURT = 0.0, 300.0

# ---- the palisade and the gate
PZ = 150.0                                       # the palisade's line (its planks' outer face is about 25 south of it)
PAL_W, PAL_E = -1000.0, 1330.0                   # its west end (in the shoulder's rock) and its east end (on the east lip)
GX = 250.0                                       # the gate's middle
GATE_HW = 360.0                                  # the gate posts stand at GX -+ GATE_HW (130 square): 590 open between them
POST_W = 130.0
LEAF_SWING = 70.0                                # how far the leaves stand open, swung in (degrees from shut): their free
                                                 # ends stand ~195 either side of GX, clear of the passage
COURT_N = PZ - 160.0                             # the forecourt's north edge: the footing, the shores and the crest
PASS_HW = 170.0                                  # the passage through the gate (narrower than the opening: the leaves)
PASS_N = PZ + 450.0                              # its north end: the camp, beyond the picture's walk

# ---- the path: in off the left edge at 0, then the ramp climbing north-east onto the forecourt
PATH_W = -1120.0                                 # its west end, at the left edge of the picture
PATH_Z = -1960.0
RAMP_A, RAMP_B = (-640.0, -1960.0), (-140.0, -1460.0)   # 0 at A, 300 at B (gradient 0.42)
PATH_HW = 200.0
PATH = [(PATH_W, PATH_Z), (-900.0, PATH_Z), RAMP_A, RAMP_B, (60.0, -1260.0)]   # (a ribbon squares its ends off
# along its first and last two segments: the extra point keeps the west end square across the path)

# ---- the forecourt (300): its south-west edge is the ramp's head (the line through B square to the ramp, x + n = -1600),
# so the forecourt meets the ramp only where the ramp has reached 300
LIP_FRONT = [(0.0, -1600.0), (1000.0, -1420.0), (1250.0, -1100.0)]   # the front lip over the drop, west to east
X_EAST = 1250.0                                                      # the east lip
COURT = [(-500.0, -1100.0)] + LIP_FRONT + [(X_EAST, COURT_N), (-850.0, COURT_N)]   # then the shoulder's foot back to the start

P.walk.ribbon(PATH, PATH_HW, smooth=False)
# the ramp is given over the whole path: before A it holds 0, beyond B it holds 300 (the forecourt, declared after, wins)
P.ramp(RAMP_A, RAMP_B, H_PATH, H_COURT, pts=[(-3000.0, -3000.0), (600.0, -3000.0), (600.0, -900.0), (-3000.0, -900.0)])
P.terrace(COURT, H_COURT)
P.terrace(L.rect(GX - PASS_HW, COURT_N - 150.0, GX + PASS_HW, PASS_N), H_COURT)   # through the gate

# ---- doors
P.exit("to_watch", L.door_zone("west", PATH_Z, 190, 250)(PATH_W))   # back down the flank to the Watch Steps
P.exit("to_yard", L.door_zone("north", GX, PASS_HW, 280)(PASS_N))   # through the gate into the camp

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-150.0, -850.0), L.FACE["north"])          # the forecourt's middle, the gate ahead
P.arrival(1, (-720.0, -1960.0), 160)                     # up from the Watch Steps: at the ramp's foot, facing up it
P.arrival(2, (GX, -320.0), 32)                           # back out of the gate from the yard, facing down the path

# ---- people
SENTRY = (720.0, -420.0)
P.npc("Sentry", SENTRY, 32)                              # before the gate, right of the way in, facing the path

# ---- logic zones and spots (what they do is in the field.toml): the press events stand along the palisade's foot, and
# the view at the front lip; each at least ~400 from the sentry, so a press there is answered by the event, not by her
CREST = (-650.0, COURT_N + 50.0)                         # the crest's foot, leaning on the footing, face to the stone
CREST_SPOT = (-650.0, -250.0)
P.event("crest", L.rect(-730.0, -330.0, -570.0, -170.0))
THISTLE_X = -340.0                                       # the plank with the painted thistle on it
PLANKS_SPOT = (THISTLE_X, -250.0)
P.event("planks", L.rect(THISTLE_X - 80.0, -330.0, THISTLE_X + 80.0, -170.0))
PLATFORM = (1080.0, PZ + 260.0)                          # the watch platform's middle, inside the palisade
PLATFORM_SPOT = (1080.0, -250.0)
P.event("platform", L.rect(1000.0, -330.0, 1160.0, -170.0))
VIEW_SPOT = (300.0, -1400.0)                             # at the front lip, the Walk back west along the cliff
P.event("view", L.rect(220.0, -1480.0, 380.0, -1320.0))

# for the logic pass: where the party first stands when the sentry sees them (the ramp's head), and the gate's middle
P.marker("ramp_head", (-100.0, -1300.0))
P.marker("gate", (GX, PZ))

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "palisade", (GX, PZ))                        # the palisade, the gate posts and lintel, the watch platform
P.piece(11, "leaves", (GX, PZ + 20.0))                   # the two gate leaves, standing open

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)
