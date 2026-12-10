"""HG_FLAGSTAIR (31704) -- Highgale Heights, the Flag Stair. The ground plan.

The monastery's last terraces step down onto the path. Three levels on a diagonal, back-left high to front-right
low: the TOP terrace (700) under the cliff, with the arch up to the Cloister in its back wall; the MIDDLE terrace
(330), the sentry's post; and the PATH (0), which runs east along the cliff top to the Long Ledge. Two flights cut
in the rock join them, zigzagging: the upper one at the west, the lower one at the east. Prayer-flag lines cross the
whole picture; south of the path the cliff falls into the Mist.

The campaign's first room on more than one level (planlib's FLOOR HEIGHT): each terrace runs up to the foot of the
wall of the one above it, a wall_line cuts them apart, and the flights are the only ways between.

(east, north) world units; north is into the picture, the camera is south. Camera "ext" (pitch 28): the top
terrace lies about canvas rows 115-145, the middle 160-230, the path 250-400.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("flagstair")
P.notes = [
    "The monastery's last terraces step down onto the path: the first room on more than one level.",
    "A Burmecian sentry on the middle terrace; the first scripted gust catches the party on the path.",
]

TOP, MID, PATH = 700.0, 330.0, 0.0
ARCH_X = -800.0
UPPER = ((-500.0, 200.0), (-500.0, 800.0))         # the upper flight: middle terrace -> top terrace
LOWER = ((100.0, -350.0), (100.0, -950.0))         # the lower flight: middle terrace -> the path

# ---- the floors (each lower one runs up to the foot of the wall above it)
P.terrace([(-1400, 500), (-150, 500), (-150, 1150), (ARCH_X + 150, 1150), (ARCH_X + 150, 1350),
           (ARCH_X - 150, 1350), (ARCH_X - 150, 1150), (-1400, 1150)], TOP)          # with the arch's passage
P.terrace([(-1100, -650), (350, -650), (350, 500), (-1100, 500)], MID)
P.terrace([(-1100, -650), (650, -650), (1200, -1150), (1200, -1850), (1000, -2300), (-150, -2350),
           (-1000, -1400)], PATH)
P.wall_line([(-1450, 500), (-100, 500)])           # the top terrace's wall
P.wall_line([(-1150, -650), (400, -650)])          # the middle terrace's wall
P.stair(UPPER[0], UPPER[1], MID, TOP, 150)
P.stair(LOWER[0], LOWER[1], MID, PATH, 150)

# ---- doors
P.exit("to_cloister", L.door_zone("north", ARCH_X, 150, 280)(1350))
P.exit("to_ledge", L.door_zone("east", -1500, 220, 280)(1200))

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-750, -200), L.FACE["east"])
P.arrival(1, (ARCH_X - 50, 900), L.FACE["south"])  # down from the Cloister
P.arrival(2, (780, -1500), L.FACE["west"])         # back from the Long Ledge

# ---- people
P.npc("Sentry", (-150, -150), L.FACE["west"])      # on the middle terrace, between the two flights

# ---- logic zones and spots
P.event("flagpost", L.rect(-1080, -400, -880, -100))     # the flag post at the middle terrace's west end
P.marker("gust", (300, -1700))                           # where the first gust catches the party

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "flagpost", (-600, -600))              # a flag post on the middle terrace's front edge
P.piece(11, "pine", (-970, -1580))                 # a wind-bent pine on the cliff edge below the path
# The art pass's pieces (artpass/flagstair.py): what the occlusion audit found strung in the air in front of floor.
# Every line from the flag post crosses in front of the top terrace; the big pine's crown leans over its west end.
# (The floor and pieces 10 and 11 are untouched. A sliced piece is drawn at its render's own depths; the foot here is
# the ground spot under its middle.)
P.piece(12, "flags_w", (-1000, -400))              # the line from the post west to the rim, over the flag post's look-at spot
P.piece(13, "flags_nw", (-1000, 400))              # the line from the post up to the cliff left of the door
P.piece(14, "flags_n", (-400, 400))                # the line from the post up to the cliff right of the door
P.piece(15, "flags_e", (-150, 0))                  # the line from the post east to the cliff behind the net
P.piece(16, "flags_torn", (-130, -520))            # the parted line's half that still flies from the post, east along the front lip
P.piece(17, "bigpine", (-1300, 150))               # the big pine on the west bench, its crown over the top terrace's corner

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)
