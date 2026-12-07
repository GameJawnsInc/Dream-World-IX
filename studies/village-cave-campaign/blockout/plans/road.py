"""HM_ROAD (31605) -- the Old Road. The ground plan.

You come out of Hollowmere's north gate at the BOTTOM of the picture (the palisade is behind the camera).
A rutted dirt road crosses an open meadow: it bends up to the LEFT, past a broken-down cart, to a
signpost at the bend where a shepherd who has lost his sheep stands in a trodden patch of grass; then it
swings back right and runs up to the dark tree line of the Thornwood at the back, a little right of
centre, where it plunges between two huge trees into the wood. A quiet passage screen with random
encounters (the Thornwood's goblins and fangs stray this far out).

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext": the bottom
canvas row is z ~ -2700, row 250 is z ~ -500, row 200 is z ~ +540, row 165 is z ~ +1500.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("road")
P.notes = [
    "The road out of Hollowmere: the gate behind the camera, the Thornwood's tree line at the back.",
    "Random encounters (Evil Forest's weakest scene) on the whole road.",
    "A signpost at the bend can be read (press); a shepherd without sheep stands by it.",
    "A broken cart by the roadside (front piece: the road runs up behind it).",
]

# The road's centre line, south (the gate) to north (the tree line). The scene re-uses it for the ruts.
ROAD = [(40, -2660), (10, -2150), (-220, -1600), (-560, -1050), (-650, -560), (-450, -20), (-60, 480),
        (220, 950), (270, 1300), (280, 1560)]
ROAD_HW = 230.0                   # half the road's width
BEND = (-760, -620)               # the trodden patch at the bend (signpost, shepherd)
SIGN = (-1200, -600)              # the signpost (just off the floor, at the patch's west edge)
CART = (-660, -2050)              # the broken cart, front-left of the road
TREES_Z = 1330.0                  # the two huge trees either side of the road's way into the wood
TREE_W, TREE_E = (-110, TREES_Z), (670, TREES_Z)   # their trunks (radius ~110) stand just off the road

# ---- the walkable floor: the road, and the trodden patch at the bend
P.walk.ribbon(ROAD, ROAD_HW)
P.walk.disc(BEND, 400)
P.walk.disc((-860, -320), 300)                         # ... widening north, where the shepherd stands

# ---- doors
P.exit("to_gate", L.door_zone("south", 40, 260, 330)(-2660))      # back through the gate, behind the camera
P.exit("to_trail", L.door_zone("north", 280, 240, 320)(1560))     # between the two trees, into the wood

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (-470, -1250), L.FACE["north"])            # mid-road, below the bend
P.arrival(1, (10, -2080), L.FACE["north"])              # out of the gate, at the bottom of the picture
P.arrival(2, (210, 960), L.FACE["south"])               # back out of the wood, just below the tree line

# ---- people
P.npc("Shepherd", (-890, -280), L.FACE["east"])         # in the patch by the signpost, looking at the road

# ---- logic zones (what they do is in the field.toml)
P.event("signpost", L.rect(-1080, -760, -860, -460))    # walk up to the post on the patch's west edge, press

# (the signpost and the cart stand OFF the floor: they are the scene's, by SIGN and CART above, not markers,
# so the layout probe has no off-mesh spots to report; each is a front piece below)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "cart", CART)
P.piece(11, "trees", (280, TREES_Z))
P.piece(12, "signpost", SIGN)        # its boards reach east over the patch: a reader behind them is hidden

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)
