"""HM_LAIR (31610) -- Bellroot Cave, the Root Chamber. The ground plan. The boss room.

You come up out of the Root Stair through a low tunnel at the bottom of the picture, pass under a thick
root arch, and step into a round cavern about 2400 across, floored with packed earth. Its walls are a web
of roots climbing into the dark. At the back a throne of braided roots cradles the LAMP-STONE, the
village's stolen light and the only light in here. Before the throne stands the ROOT WARDEN.

Walking up to the Warden (the warden_wakes band across the chamber in front of it) wakes it: a real
battle. Once it is down (boss_down) the throne can be searched (take_stone) for the lamp-stone.

(east, north) world units; north is into the picture, the camera is south. Camera preset "cave" (pitch
36): the bottom canvas row is z ~ -2200, row 250 is z ~ -380, row 160 is z ~ +1180; half-width ~1050 at
the bottom.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("lair")
P.notes = [
    "The boss room: a round root-walled cavern; the lamp-stone glows in a throne of roots at the back.",
    "The Root Warden stands before the throne; walking up to it (warden_wakes) starts the fight (boss_down).",
    "After the fight the throne can be searched (take_stone): the lamp-stone (stone_taken).",
]

CX, CZ, CR = 0.0, -150.0, 1150.0      # the cavern floor: a disc
THRONE = (0.0, 1020.0)                # the root throne at the back (off the floor, against the wall)
ARCH_Z = -1420.0                      # the root arch where the tunnel opens into the chamber
WARDEN = (0.0, 330.0)
KNUCKLES = ((-950.0, 340.0, 200.0), (1010.0, -530.0, 190.0))   # (east, north, hole radius); scenes/lair.py reads these

# ---- the walkable floor
P.walk.ribbon([(0, -2180), (-30, -1880), (0, -1500), (0, -1100)], 270)          # the tunnel up from the stair
P.walk.disc((CX, CZ), CR)                                                         # the chamber
P.walk.cut_disc(THRONE, 330)                                                      # the throne's root nest (off the floor)
# two root knuckles: low humps of root at the foot of the wall, each hole reaching the floor's edge so no
# floor is left behind them (scenes/lair.py keeps every root inside its hole and under ~80 tall)
for (kx, kn, kr) in KNUCKLES:
    P.walk.cut_disc((kx, kn), kr)

# ---- doors
P.exit("to_depths", L.door_zone("south", -10, 270, 330)(-2180))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then the one door that leads here
P.arrival(0, (0, -1560), L.FACE["north"])
P.arrival(1, (-10, -1680), L.FACE["north"])            # up the tunnel from the Root Stair

# ---- the boss: before the throne, facing the way in
P.npc("Root Warden", WARDEN, L.FACE["south"])

# ---- logic zones (what they do is in the field.toml)
# two bands across the whole chamber in front of the Warden: any approach to it (or to the throne) crosses
# both, south one first (a [behavior] `near` cannot write boss_down, and a ring short of the walls could be
# walked around to the throne). Two, because an [[event]] writes one flag, and the engine fires ONE tread region per
# frame, so the two may not overlap: warden_wakes (south) raises the behavior's public flag -> the battle;
# warden_story (just north of it) writes boss_down, crossed on the way on to the throne.
# They sit as near the Warden as the throne approach allows (wakes 390-590 south of it, story 170-370): any
# route to the throne crosses them, and nothing south of them (the tunnel, the arrivals) is touched.
P.event("warden_wakes", [(-1150, -260), (1150, -260), (1150, -60), (-1150, -60)])
P.event("warden_story", [(-1150, -40), (1150, -40), (1150, 160), (-1150, 160)])
# the throne: press here, once the Warden is down, for the lamp-stone
P.event("take_stone", L.rect(-340, 470, 340, 730))

# ---- spots the field.toml / art pass use
P.marker("lamp_stone", THRONE)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "arch", (0, ARCH_Z))

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)
