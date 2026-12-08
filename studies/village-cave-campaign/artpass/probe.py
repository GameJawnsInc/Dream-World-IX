"""Photograph a room's art pass in the real game: the picture, and its front pieces doing their job.

    HM_ROOM=hall py tools/play.py studies/village-cave-campaign/artpass/probe.py      # lane | hall | trail | gate | road | mouth | depths | lair | square | inn | elder
    HM_ROOM=hall HM_TRIPS=hall-stalagmite,hall-stal-front py tools/play.py ...        # only the named trips (they still run in order)

New Game, warp to the room, a frame at the default spawn; then each trip in ROUTES, a frame and a check at
its end (Zidane stands there, on that room). The harness walks straight lines, so every trip is a list of
waypoints round what is in the way (a pond, an NPC, a stalagmite). Frames land in the run's shots/ folder.

    lane   the jetty out to the Fisher (the mooring posts, piece 12), the Elder's yard, and up the side path
           behind the garden fence (piece 11). The doorstep is the warp in, so the porch (10) is not stood behind.
           The follow-up pass adds hut 2's shut door (its dark lantern beside it) and the lane's east end, short of
           the square's door, the Fisher's upturned boat on the bank below it.
           The depth-slices re-cut adds a spot before the porch's west post, one 125 north of the garden's north fence
           (as close behind piece 11 as the side path allows) and one on the lane south of the garden, the fence
           behind him. The jetty's posts (12) are stood behind by the Fisher himself (150 north of their foot): his
           body keeps a walker 150 further back.
    hall   behind the mid-floor stalagmite (piece 12), the chest's nook, and under the tunnel arch (13). The follow-up pass
           adds the back wall's foot, under the thickest of the glowworms, and the walk's west edge beside the pool.
           The depth-slices proof adds four spots round the stalagmite: in front of it close, beside it, behind it as close
           as the walk allows (270 from its foot), and 420 behind it.
    trail  behind the west foreground trunk (10), over the bridge behind its near rail (12), off the bridge's
           east end behind the east trunk (11), the mossy hollow, and up to the leaning trunks of the way out (13).
           The arch's foot is inside the north door's zone, so the walk stops short of it (z 1220 is the door).
           The follow-up pass adds the bridge's west end beside the dark way lantern, and the hollow's north side under
           the face of layered rock (320 from the chest: its body reaches 160 and his 96; the trip goes west first, round it).
           The depth-slices re-cut adds the walk's south edge behind each big trunk (10, 11) and the deck's south edge
           behind the near rail (12). Nobody can stand in front of those three (the trunks' feet are 400 south of the
           walk, the rail's south side is the creek), nor behind the leaning trunks (13: their foot is past the door).
    gate   behind the barrel stack (piece 11), at the notice board, by the woodpile; then, with elder_quest set (the
           Gatekeeper steps aside out of the arch; FLAGS re-warps the room after setting it), through the arch and on
           along the road, short of the road door's zone (z 1180), then to the road's east edge just past the gate,
           where the east post and the palisade (piece 10) stand between him and the camera.
           The follow-up pass adds the hut's door, the yard's north edge beside the cold brazier, and a spot close
           behind the east post (140 north of the piece's foot: the one-depth-per-piece fault shows there).
           The depth-slices re-cut adds the yard's north edge before the west leaf and the palisade, and a spot in the
           arch 110 south of the east post (elder_quest set: the Gatekeeper is out of it); the spot close behind the
           east post is the proof (the old cut drew all of him over the post there).
    road   from the spawn to the road's west edge behind the broken cart, whose raised shafts (piece 10) cross him; up
           the bend from the south to the signpost (piece 12), as far behind its post as a reader can stand (80: in the
           game the Shepherd's body reaches 200 from where he stands, so every route keeps 290 clear of him; at that
           margin the engine draws the reader over the boards); then up the road to between the two huge trees (piece
           11), just short of the north door's zone (z 1240), and to the west trunk's foot. The engine keeps him 80
           inside the walkmesh's edge, so there the trunks only touch his sides (2% of him): piece 11 covers a walker
           only once he is in the door's zone, leaving.
           The follow-up pass (its cut depth-sliced from the start) tests each piece from both sides where the walk
           allows: hard behind the shafts' tips and south-east of them (the cart); south of the signpost (all of him
           over the boards) and 100 north of it (the boards over him; 251 from the Shepherd: at 215 he did not stick, once); the foot of each giant
           (nobody gets behind them short of the door). It adds the bend's north end, looking across at the fold.
    mouth  behind the west boulder (piece 11), at the arching root's read, up into the cave mouth as far as the door's zone
           allows (z 930 is the door; the lip, piece 10, has its foot at z 860, so nobody can stand far enough behind it for
           the engine to draw it over him: like the road's giants, it does its work only as he leaves), in front of the
           campfire and behind it (the fire's light layer is added over him behind it, and under him in front), and in the
           save moogle's press zone by the lantern. Every route keeps 300 clear of the Lost Hunter.
           The follow-up pass (its cut depth-sliced) tests each piece from both sides where the walk allows: south-east of
           the boulder (all of him over it; behind it is the first trip), the lip's two jambs short of the door and a spot
           before it; then the lamps, whose light layers stand at their ground spots' depths: south of the lantern's spot
           (he covers its glow) and north of it (the glow over him); and the dark way lantern right of the mouth. Neither
           piece carries a lamp, so both are sliced.
    depths from the landing under the hall's tunnel west along the first leg, down the west turn and out onto the great
           root over the break (its middle), on across the second leg and down the east turn to the low leg, over the spur's
           root onto the island, up to the chest (the chest's body reaches 160 and his 96, so he stops 256 from it: the
           trip ends 270 north of it); then back over the spur, west along the low leg and down the last leg to just short
           of the Root Chamber's door (its zone starts at z -1860), where the low arch (piece 10) covers his legs. The
           column (piece 11) is not stood behind: it overlaps a walker only on the island's south-east, all of it inside
           the chest's 256, so no walker reaches a spot where the engine would draw it over him. Every target is at
           least 80 inside the walkmesh.
           The follow-up pass (its cut depth-sliced) adds the first leg under the hall's glowworms; the island's east edge,
           as near the column as the chest's body lets him; the low leg's middle, over the great roots; and the last leg's
           west and east edges just short of the door's zone, under each end of the arch. Nobody can stand in front of
           either piece: the arch's foot is 440 past the door's zone, the column's is off the island to its south.
    lair   the spawn with the Root Warden standing before the throne; then up the tunnel and under the root arch (piece 10)
           into the chamber, to (0, -1000): 420 north of the arch's foot, where the lintel draws over his head and
           shoulders, and still 740 short of the warden_wakes band (z -260), so the battle does not start. (At -1140, his
           feet 57 depth units behind the foot, he was drawn over the lintel: the engine depth-tests him per vertex, and his
           head, 440 up, is 65 depth units nearer the camera than his feet, so it was 8 in FRONT of the piece's plane. At
           -1020 it is 16 behind it. A piece meant to cover a walker's head wants his feet 65+ behind its foot here.) Then boss_down (8801) is set (FLAGS: the room is warped into again, so the [[on_entry]] removes
           the Warden and the bands are off) and the walk goes on: across the bands to the chamber's middle, to the west wall
           among its roots (the light falling away from the stone), and up to the throne's foot in the stone's press zone
           (take_stone, z 470-730; the walk ends 130 short of the nest's edge). The press is not pressed.
           The follow-up pass (its cut depth-sliced) tests the arch from both sides, all of it south of the warden_wakes
           band and before boss_down is set (the Warden stands; no battle): three spots 100-110 south of its foot (all of
           him over it); 90 north of its foot, under the lintel; (0, -1140), where one layer drew him over the lintel; the
           old spot; and behind each leg at the chamber's rim (the legs' feet are at x -400 and 400, off the walk). It adds
           a spot by the east wall under the dead lanterns. The arch carries no lamp (the stone and its glow are in the
           plate, far behind it), so it is sliced.
    square the wide plaza (768 wide, it scrolls). The once-only entry narration (sq_arrived, 8712) is set before the first
           warp (PRE), so control comes straight back. From the spawn: behind the front fence (piece 11) on the plaza's
           south-west rim; west to the far left end, the lane to Pond Lane short of its door's zone (x -2290); back east and
           up the path to the Lantern Inn, short of its door's zone (z 320); across the plaza's north side behind the shrine
           (piece 10), 560 north of its foot; on, north of the Child, to beside the water pump (piece 12: its walk is cut 110
           round it and the plaza's rim is 170 north of it, so nobody stands squarely behind it; the trip ends 200 west-north
           -west of it, 70 behind its foot); round the plaza's east side, north of the Lamplighter, to beside the south-east
           lantern post (piece 13), 320 north of its foot (the spot behind it on screen, about 140 further east, is off the
           walk: the post stands on the rim, so it covers at most a walker's side there, and the trip ends with it at his
           right); and up the gate lane, the far right end, short of its door's zone (z 1130). Every route keeps 230 or more
           clear of the Shrine Keeper, the Lamplighter and the Child (a black mage's body reaches about 200).
           The follow-up pass (the cut is depth-sliced) adds seven spots: 460 south of the shrine and 460 north of it (as
           close as its plinth's cut lets a walker come); the north rim under the inn's new sign; 230 south of the pump and
           170 east of it; 285 north of the lantern post's foot; and the rim behind the fence's broken panel, where a root
           has come up through it (the root is the fence's piece).
    inn    the Lantern Inn (a cut-away round room; the camera is pitch 27, where a walker's head, 440 up, is 50 kit depth units
           nearer than his feet). From the spawn inside the door: behind the near table (piece 12), 370 north of its centre
           (the walk keeps 350: the table's cut is 270 and the engine keeps him 80 inside), 82 depth units behind its foot;
           on behind the far table (13), 370 north of it, 82 behind; under the beam's east lantern (15), 520 north of the
           beam, 116 behind its foot, his head in the lantern's glow (a light layer: drawn over him behind the beam); up to the
           stall (14/16), 285 short of the Shopkeeper; across to the inn counter (11) in front of the Innkeeper, 260 short of
           him (nobody can stand behind the counter: the plan cuts the alcove out of the walk); to the hearth, 250 north-east
           of the save moogle and out of its zone (its press would open the save menu: nothing is pressed); and back to the
           front wall's inside east of the door (piece 10, 89 behind its foot), among the oil cans. The stair's foot is off the
           walk (the plan cuts the stair out from 870). Every target is 80 or more inside the walkmesh, and every route keeps
           230 or more clear of the Lamplighter, the save moogle and the two tables' cuts.
           The follow-up pass adds the other side of each piece: 370 south of the near table and of the far one (all of him
           over them), inside the stub west of the door (behind the west door leaf, which stands open outward now, and the
           cans), the doorway itself between the two leaves (70 short of the door's zone), and the floor before the stall's
           north half (16), 318 from the Shopkeeper. Nobody can stand behind the counter or the stall (the keepers do).
    elder  New Game is the room's first state: the Elder at his desk, the Apprentice by the cot's foot; nobody is talked to
           and the cradle is not pressed. From the spawn: to the wall stub west of the door (piece 10 covers his legs);
           round the cold hearth to its north side (its tripod and pot stand to its south-west, so piece 13 only touches his
           feet there: nobody can get behind them); round the cradle's east side, 330 clear of the Apprentice, to 310 north
           of its foot (he stood 280 north of it), where the bowl, the hands and the stem (piece 12) cover all of him but
           his hair's crown (stood 220 north of it, the first run, his head was drawn over the bowl: the engine depth-tests
           him per vertex and his head is nearer the camera than his feet, so it wants his feet ~270 behind); across to the
           desk's north end, as far as the Elder lets him (at the trip's end the heaped desk and the chair, piece 14, would
           cover a quarter of him, his feet 290 behind its foot, but it is 273 from the Elder: his body stops him 45 short,
           where the chair covers only his side and the Elder stands before him on screen); to
           the round window, behind the empty cradle on screen; back under the beam's dark lantern (piece 11 hangs above every
           walker's head on screen, so it covers nobody); and up the cot's room side to its head. Every other spot keeps 290
           or more clear of both, and 280 off the hearth's middle.
           The follow-up pass (its cut depth-sliced: the last room) tests each piece from both sides: inside the stub east
           of the door and on the sill between the posts (10); 300 south-east of the hearth and 297 north of it (13); 215
           south of the cradle's foot and 215 north of it, as close as its cut lets him, then the first pass's spot (12);
           under the dark lantern (11), in the pool of dusk the round window lays beside the cradle. Then stone_returned
           and elder_quest are set (FLAGS: the room is warped into again; the hand-over wants stone_taken, so no cutscene
           starts) and the Elder is at the hearth: before the desk, 50 south of its foot, and north of its chair, 277
           behind its foot (14), where the Elder's body kept a walker away in the first state. Every route keeps 245 or
           more clear of the Elder and the Apprentice wherever they stand.
"""
import math
import os

ROOMS = {
    "lane": (31601, {
        "lane-jetty": [(-640, -1060), (-650, -1250), (-650, -1600)],
        "lane-yard": [(-650, -1250), (-700, -980), (-820, -640), (-520, -250)],
        "lane-porch-front": [(-745, -110)],                        # (depth slices) before the porch's west post: all of him over it
        "lane-fence": [(-820, -640), (-700, -980), (-250, -1060), (150, -1110), (330, -920), (315, -780), (315, -540), (480, -340), (620, -320),
                       (1000, -250)],
        "lane-fence-near": [(935, -345)],                          # (depth slices) 125 north of the garden's north fence, as close as the path allows
        "lane-hut": [(1100, 30)],                                  # (follow-up) hut 2's shut door, its dark lantern beside it
        "lane-east": [(1000, -250), (620, -320), (480, -340), (315, -540), (315, -780), (330, -920), (600, -1190), (880, -1260)],   # short of the square's door
        "lane-fence-front": [(755, -1125)],                        # (depth slices) on the lane south of the garden: all of him over the fence
    }),
    "hall": (31608, {
        "hall-stalagmite": [(0, -1000), (150, -700), (650, -380), (600, -60), (420, 10)],
        # (depth slices) round the stalagmite (its foot is (380, -300), its cut 190, so a walker's centre gets to 270):
        "hall-stal-front": [(650, -60), (690, -380), (640, -560), (380, -585)],   # in front of it, close: all of him over it
        "hall-stal-beside": [(640, -560), (690, -300)],                           # beside it
        "hall-stal-behind": [(640, -40), (380, -25)],                             # behind it, as close as the walk allows
        "hall-stal-behind-far": [(380, 120)],                                     # a little further behind
        "hall-arch": [(600, 400), (750, 760), (800, 940), (835, 1050)],   # a short last leg: the door's zone starts at z 1120
        "hall-chest": [(750, 760), (600, 400), (0, 300), (-460, 470)],
        "hall-back": [(-200, 450), (0, 820)],                      # (follow-up) under the back wall's glowworms
        "hall-pool": [(-200, 450), (-640, 230)],                   # (follow-up) the walk's west edge, the pool beside him
    }),
    "trail": (31606, {
        "trail-trunk-w-near": [(-1520, -1750), (-1245, -1700)],    # (depth slices) the walk's south edge, as near the west trunk as it gets
        "trail-trunk-w": [(-1520, -1750), (-1180, -1300)],
        "trail-lantern": [(-850, -930), (-720, -660)],             # (follow-up) the bridge's west end, the dark way lantern
        "trail-bridge": [(-850, -930), (-560, -820), (0, -820)],
        "trail-rail-near": [(0, -940)],                            # (depth slices) the deck's south edge, hard behind the near rail
        "trail-trunk-e": [(380, -820), (640, -816)],
        "trail-trunk-e-near": [(640, -1015)],                      # (depth slices) the walk's south edge behind the east trunk
        "trail-hollow": [(930, -680), (1230, -380), (1330, -120), (1850, 120), (2400, 330), (2700, 420)],
        "trail-rock": [(2500, 400), (2560, 640)],                  # (follow-up) the hollow's north-west, under the rock;
                                                                   # west first, round the chest's body (it reaches 256)
        "trail-arch": [(2400, 330), (1850, 120), (1420, 60), (1620, 600), (1820, 1130)],
    }),
    "gate": (31602, {
        "gate-barrels": [(300, -1620), (560, -1680)],
        "gate-notice": [(300, -1620), (620, -1450)],
        "gate-hut": [(700, -800)],
        "gate-brazier": [(520, -440)],
        "gate-woodpile": [(200, -1000), (-480, -420)],
        "gate-leaf-front": [(-245, -345)],                         # (depth slices) the yard's north edge before the west leaf: all of him over it
        "gate-arch-front": [(0, -700), (0, -100), (115, 190)],     # (depth slices; elder_quest) in the arch, 110 south of the east post
        "gate-arch": [(0, -700), (0, 0), (30, 400), (40, 640)],
        "gate-road": [(60, 850), (30, 1030)],
        "gate-post": [(60, 760), (235, 720)],
        "gate-post-near": [(150, 440), (150, 385)],                 # the second leg takes him to the walk's edge (the first stops within its tolerance)
    }),
    "road": (31605, {
        "road-cart": [(-640, -1330)],
        "road-cart-near": [(-440, -1480)],                         # (follow-up) hard behind the raised shafts' tips, at the walk's west edge
        "road-cart-front": [(-320, -1720)],                        # (follow-up) south-east of the shafts: all of him over the cart
        "road-sign-front": [(-700, -1000), (-700, -760), (-1040, -760)],   # (follow-up) 140-175 south of the post: all of him over the boards
        "road-sign": [(-1040, -520)],                              # behind the boards: he ends at (-1010, -500), 100 north of the post, 251 from the Shepherd
        "road-fold": [(-1060, -760), (-560, -760), (-560, -300), (-400, -60)],   # (follow-up) the bend's north end, the Shepherd's fold across the meadow
        "road-trees": [(-60, 480), (220, 950), (270, 1180)],
        "road-tree-w": [(110, 1140)],
        "road-tree-e": [(400, 1190)],                              # (follow-up) the east giant's foot
    }),
    "mouth": (31607, {
        "mouth-boulder": [(-600, -1250), (-1000, -1180)],
        "mouth-boulder-front": [(-600, -1300), (-650, -1700), (-930, -1760)],   # (follow-up) south-east of it: all of him over it
        "mouth-roots": [(-600, -1300), (-900, -700), (-850, -180)],
        "mouth-lip": [(-500, 100), (-220, 450), (-220, 840)],
        "mouth-lip-west": [(-220, 600), (-350, 840)],              # (follow-up) by each jamb's foot, short of the door (z 930)
        "mouth-lip-east": [(-220, 600), (-90, 840)],
        "mouth-lip-front": [(-220, 560)],                          # before the lip: all of him over it
        "mouth-fire-front": [(-220, 450), (-100, -300), (-100, -1100), (560, -1150)],
        "mouth-fire-behind": [(880, -1000), (880, -560), (560, -560)],
        "mouth-save": [(600, -480)],
        "mouth-lantern-front": [(900, -620)],                      # (follow-up) south of the lantern's spot: he covers its glow
        "mouth-lantern-behind": [(900, -230)],                     # north of it: the glow is added over him
        "mouth-way-lantern": [(600, -100), (400, 330)],            # under the dark way lantern right of the mouth (the plate's)
    }),
    "depths": (31609, {
        "depths-leg1": [(430, 1250), (-200, 1265)],                 # (follow-up) the first leg, under the hall's glowworms
        "depths-bridge": [(-850, 1215), (-1000, 900), (-990, 520), (-820, 260), (-400, 255), (0, 258)],
        "depths-east-turn": [(400, 255), (820, 250), (990, -20), (970, -430), (780, -820)],
        "depths-island": [(600, -900), (635, -1150), (640, -1430)],
        "depths-column": [(780, -1500)],                           # (follow-up) the island's east edge, as near the column as the chest lets him
        "depths-leg3": [(630, -1000), (100, -840)],  # (follow-up) the low leg, over the great roots coming up from below
        "depths-arch": [(-560, -810), (-700, -1150), (-620, -1600), (-630, -1790)],
        "depths-arch-west": [(-730, -1780)],                       # (follow-up) the walk's west edge, as near the arch's west post as the door lets him
        "depths-arch-east": [(-480, -1780)],                       # ... and its east edge
    }),
    "lair": (31610, {
        # (follow-up; the arch is depth-sliced) south of the arch (its foot is z -1420): all of him over it
        "lair-arch-front": [(0, -1530)],
        "lair-arch-front-w": [(-170, -1520)],
        "lair-arch-front-e": [(170, -1520)],
        "lair-arch-under": [(0, -1500), (0, -1330)],               # 90 north of its foot: as close behind it as he can stand
        "lair-arch-near": [(0, -1140)],                            # the first pass's failing spot (one layer drew him over the lintel)
        "lair-arch": [(0, -1000)],
        "lair-arch-west": [(-400, -1150)],                         # behind each leg, as near as the chamber's rim lets him
        "lair-arch-east": [(0, -1050), (400, -1150)],
        "lair-middle": [(0, -1300), (0, -700), (0, -150)],
        "lair-west": [(-450, -100), (-950, -80)],
        "lair-throne": [(-450, -100), (0, 200), (0, 560)],
        "lair-east": [(700, 380)],                                 # (follow-up) under the east wall's dead lanterns, the veins underfoot
    }),
    "square": (31600, {
        "square-fence": [(-500, -1650), (-880, -1560)],
        "square-west": [(-1300, -1350), (-1800, -1180), (-2150, -1210)],
        "square-inn": [(-1800, -1100), (-1350, -500), (-1500, 0), (-1620, 220)],
        "square-shrine": [(-1200, 100), (-600, 100), (-50, 60)],
        "square-pump": [(0, 300), (200, 470), (510, 450)],
        "square-lamppost": [(650, 0), (1000, -700), (1450, -950), (1480, -1060)],
        "square-gate": [(1350, -500), (1850, 150), (2060, 700)],
        # (follow-up, the depth-sliced cut) each front piece from both sides, as close as the walk allows
        "square-shrine-front": [(1350, -500), (700, -1000), (0, -960)],          # 460 south of the shrine's foot: all of him over it
        "square-shrine-close": [(600, -900), (620, -300), (300, -100), (0, -40)],  # 460 north of it, round its east side (331 from the Child)
        "square-sign": [(-400, 150), (-720, 400)],                                 # the north rim under the inn's sign
        "square-pump-front": [(-400, 150), (300, -100), (700, 150)],               # 230 south of the pump's foot
        "square-pump-east": [(960, 200), (870, 370)],                              # 170 east of it, level with its foot: the rim's edge
        "square-lamppost-close": [(1000, -700), (1450, -800), (1500, -1085)],                  # 285 north of the post's foot, as near as the rim lets him (258 from the Lamplighter)
        "square-fence-root": [(1450, -800), (900, -700), (600, -1300), (0, -1620), (-640, -1670)],          # the rim behind the fence's broken panel, where the root comes through
    }),
    "inn": (31603, {
        "inn-table-near": [(0, -900), (250, -700), (440, -650)],
        "inn-table-far": [(500, -250), (350, 40), (130, 100)],
        "inn-lantern": [(380, 20)],
        "inn-stall": [(500, -250), (640, -560)],
        "inn-counter": [(250, -700), (-150, -560), (-200, -450), (-340, -260)],
        "inn-hearth": [(-200, -450), (-200, -660), (-300, -950), (-380, -800)],   # east of the save zone, 280 from the Lamplighter (by the hearth since the follow-up)
        "inn-front": [(-300, -850), (0, -1350), (560, -1400), (680, -1280)],
        # the follow-up pass: each piece from the side the first trips do not stand on
        "inn-table-near-front": [(420, -1390)],                                   # 370 south of the near table: all of him over it
        "inn-leaf-west": [(0, -1450), (-300, -1500)],                             # inside the stub, behind the west door leaf and the cans
        "inn-doorway": [(0, -1450), (0, -1650)],                                  # in the doorway between the open leaves, 70 short of the door's zone
        "inn-table-far-front": [(0, -1450), (-130, -1000), (120, -640)],          # 370 south of the far table, on the rug's edge
        "inn-stall-north": [(500, -650), (686, -350)],                            # before the stall's north half (16), 318 from the Shopkeeper
    }),
    "elder": (31604, {
        "elder-stub": [(-240, -1400)],
        # the follow-up pass (the cut is depth-sliced): each piece from both sides, as close as the walk allows
        "elder-stub-east": [(0, -1300), (300, -1390)],                 # inside the stub east of the door, the barrel and pots beyond it
        "elder-doorway": [(0, -1300), (0, -1545)],                     # on the sill between the posts, 75 short of the door's zone
        "elder-hearth-front": [(0, -1300), (-300, -1150), (-420, -1230)],   # 300 south-east of the hearth's middle: all of him over it
        "elder-hearth": [(-300, -1000), (-420, -770), (-560, -720)],
        "elder-cradle-front": [(-420, -770), (-300, -1000), (0, -950), (0, -745)],   # 215 south of the cradle's foot (its press zone; not pressed)
        "elder-cradle": [(230, -700), (300, -450), (150, -270), (0, -290), (0, -345)],   # as close behind it as he can stand: the last leg
                                                                       # walks him onto the edge of its cut (205 north of its foot)
        "elder-cradle-far": [(0, -220)],                               # the first pass's spot, 310 north of it
        "elder-window": [(0, 140)],
        "elder-beam": [(0, -220), (300, -300), (260, -680)],           # under the dark lantern, in the pool of dusk beside the cradle
        "elder-cot": [(480, -450), (540, -250)],
        # stone_returned (FLAGS): the Elder is at the hearth and the desk is free
        "elder-desk-front": [(100, -900), (-260, -560), (-547, -554)], # before the desk, 50 south of its foot: all of him over it
        "elder-desk": [(-521, -228), (-575, -205)],                    # beside the chair's back, 280 north of the desk's foot: the last
                                                                       # leg walks him into the corner of the shelves and the desk's cut
    }),
}
# story flags set right after New Game, before the room is first warped into (the square's once-only narration)
PRE = {
    "square": {8712: True},
}
# story flags set before a trip, then the room is warped into again so it reads them (an NPC row's flag condition
# is read once, when the room loads)
FLAGS = {
    "gate": {"gate-arch-front": {8800: True}, "gate-arch": {8800: True}},          # elder_quest: the Gatekeeper stands aside, the arch is free
    "lair": {"lair-middle": {8801: True}},        # boss_down: the Warden is gone and the bands are off (no battle)
    # elder_quest + stone_returned, stone_taken clear: the room's last state, the Elder at the hearth, the Apprentice at
    # the east shelves; the hand-over cutscene and its reward want stone_taken, so nothing starts
    "elder": {"elder-desk-front": {8800: True, 8803: True}},
}


def run(g):
    key = os.environ.get("HM_ROOM", "lane")
    field, trips = ROOMS[key]
    st = g.newgame()
    g._log(f"New Game landed on field {st.field_id}")
    g.no_encounters(True)
    for bit, value in PRE.get(key, {}).items():
        g.flag(bit, value)
    g.warp(field, entrance=0)
    g.wait_frames(90)
    g.check(g.state.field_id == field, f"{key} ({field}) is up", f"field {g.state.field_id}")
    g.shot(f"{key}-spawn")
    only = [t for t in os.environ.get("HM_TRIPS", "").split(",") if t]      # HM_TRIPS=a,b: only those trips, in ROUTES' order
    for name, points in trips.items():
        if only and name not in only:
            continue
        if name in FLAGS.get(key, {}):
            for bit, value in FLAGS[key][name].items():
                g.flag(bit, value)
            g.warp(field, entrance=0)
            g.wait_frames(90)
        for (x, z) in points:
            try:
                g.walk_to(x, z, tolerance=60.0, max_bursts=40)
            except Exception as err:                     # noqa: BLE001 -- a frame is still worth having
                g._log(f"{name}: walk to ({x}, {z}) ended: {err!r}")
        g.wait_frames(30)
        st = g.state
        x, z = points[-1]
        px, _py, pz = st.pos
        near = px is not None and math.hypot(px - x, pz - z) <= 90.0
        g.check(st.field_id == field and near, f"{name}: stood at ({x}, {z}) on {key}", f"field {st.field_id} at {st.pos}")
        g.shot(name)
