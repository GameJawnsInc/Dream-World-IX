"""Walk one Highgale Heights blockout room in the game with the test harness.

    py tools/play.py studies/aerie-campaign/blockout/walk_room.py          (HG_ROOM=lift by default)

For the room: every arrival in its scene.toml (warp there, a frame), each of the room's SPOTS below (walk there, a
frame), and each of its press EVENTS (walk into the zone, press: the text must be THAT event's message from the
field.toml, not just any text -- the Bell Loft's telescope was once answered by Ondine standing near it). At every
arrival and spot the engine's own player height is checked against the plan's floor height there (planlib's FLOOR
HEIGHT; 0 on a flat room), so a raised floor the engine did not raise fails.

DOORS: each door whose far room is registered in the game is walked (from entrance 0, into its zone): the game must
load the far room and put the player on that room's arrival for the door's entrance, at its floor height. A door to
a room not yet deployed is skipped and named (walking it would black-screen the game). A door that turns with the
story (the `later` rows of its [[gateway]] in the field.toml) is walked once as it is at first and once more after
each flag that turns it; one that waits for a flag gets that flag first. The walk clears those flags again.
(The turning is tested against a stand-in for the game, tests/test_zone_tool.py; no room had such a door yet.)

Writes ../out/<key>/walk.json (gitignored).
"""
import json
import os
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))
sys.path.insert(0, str(HERE))
import hm  # noqa: E402

RM = hm.use_our_rooms()
from ff9mapkit.content.pathfind import region_goal  # noqa: E402

# per room: spots to walk to (x, z) and press events (name, stand-at (x, z), face)
SPOTS = {
    # the art pass's front pieces, in walking order from the jetty's arrival: the jetty's end in front of the gantry and
    # the basket; behind the wheel's west half and behind its east half (the winch event below stands in front of it);
    # behind the mooring bollard; the front lip; in front of the store's goods, beside them, and behind them; the
    # north-east; in front of the gate (its arch is the door's zone); under the banner at the back wall's foot (every
    # spot 90 and more from a floor edge or a hole in the floor but the first, 80 from the boards' end; 230 and more
    # from Old Pell and the sentry; each was reached within 15)
    "lift": {"spots": [(-840, -985), (-380, -470), (-60, -540), (150, -1040), (500, -1350), (1100, -810), (900, -430),
                       (1120, -60), (1050, 50), (510, 420), (40, 450)],
             "events": [("winch", (-255, -905), "north")]},
    # the art pass's front pieces, in walking order from the middle level's arrival: behind the flag post; under the tie
    # end of the parted line's flying half (it runs east along the front lip, 560 and more overhead: nobody can stand in
    # front of it and be covered); at the upper flight's foot, behind its three near flags; on the middle level's east,
    # behind its far flag, and under the east line; half-way up the upper flight under the north line, the top level's
    # west behind the west line and at its corner under the big pine's crown; then half-way down the lower flight, the
    # gust's marker on the path, in front of the cairn (which stands off the floor), in front of the edge pine's crown
    # and behind it twice (every spot 200 and more from a door's zone, 400 and more from the sentry, and 130 and more
    # from a flight's side: at (-300, 300), 10 inside the floor's edge beside the upper flight, the player stopped 81
    # short of that edge and the router gave up pushing, so the spot passed only by this walk's tolerance)
    "flagstair": {"spots": [(-600, -430), (-350, -540), (-500, 120), (60, 300), (200, 200), (-500, 500), (-1000, 850), (-1280, 640),
                            (100, -650), (300, -1700), (880, -1080), (-450, -1800), (-750, -1450), (-820, -1250)],
                  "events": [("flagpost", (-960, -250), "west")]},
    # the art pass's front pieces first, a spot just in front of and just behind each one a walker can get near, in
    # walking order: the lower court (the cistern from the front, behind bell 6 on the gale gate's gallows, behind the
    # gate's east post, beside the cistern's back, behind the west post, at the wall's foot under the lower fog net,
    # the west front, by the lift gate), half-way up the west flight, the middle court (under the bell frame, behind
    # the lower net, the middle, in front of the upper net and of the stall), the upper court up the east flight
    # (behind the upper net, behind the stall, under the Rain Hall's flag line, the middle, behind the bell frame),
    # half-way up the centre flight, the high ledges; the events from the top down. (Two things the router cannot do
    # here, though a person can: stand in the 160 between the cistern's back and the lower wall and get out again;
    # stop within 100 of a door's zone. The cistern's three spots are taken in one visit: the way to them is the gap
    # between its rim and the gale gate's zone.)
    "cloister": {"spots": [(1750, -2090), (1850, -2120), (1660, -2160), (1500, -1590), (1000, -2160), (-300, -1560),
                           (-1300, -2050), (-1690, -1640), (-900, -1450), (-1700, -760), (-300, -1300), (700, -800),
                           (1400, -760), (1500, -960), (1500, -480), (1800, -520), (2100, -480), (500, -150),
                           (-1700, -380), (-250, 150), (-800, 650)],
                 "events": [("spear_rack", (-1600, 660), "north"), ("bell", (-1330, -380), "west"),
                            ("fognet", (-250, -1620), "north")]},
    # the art pass's front pieces, in walking order from the default arrival: the front corners and the front edge's
    # middle (behind the sawn stub, which is drawn over a walker's feet all along it); in front of the east post and its
    # lamp; up the east gap past the basin; behind the east post; the back strip east; behind the drips east of the
    # middle and west of it (the second is where the shaft's band crosses a walker on the screen: he is behind it, and
    # it is added over him); the back strip west; behind the west post; the west gap by the west alcove; under the
    # shaft west of the basin (nobody can stand IN it: it comes down into the basin); in front of the basin beside the
    # Elder. Then the events round the basin: the carving behind it, the slot window, the basin, the guest's alcove
    # (every spot 85 and more from a floor edge or a hole, 190 and more from an NPC)
    "rainhall": {"spots": [(-600, -1450), (0, -1650), (650, -1450), (610, -270), (785, 50), (640, 230), (500, 420), (300, 300), (-320, 300),
                           (-450, 420), (-640, 230), (-780, 250), (-600, -290), (-330, -300)],
                 "events": [("carving", (0, 420), "north"), ("slot_window", (-770, -90), "west"),
                            ("rain_basin", (260, -330), "north"), ("bedroll", (800, -350), "east")]},
    # the art pass's front pieces, in walking order from the floor's middle (330 everywhere but the stair): the floor's
    # front edge over the section; beside the bed; between the bed and the desk (behind the one, in front of the other);
    # the middle; the back east by Ondine; the back middle under the centre arch, 100 from the wall (the game's window
    # is highest from here: its top is 155 rows above the walker's feet); behind the bell and its curb, between
    # the well and the back wall; the north-west corner, behind the chimes; east of the well; in front of the bell;
    # south of the chimes and behind the rail; behind the rail's middle; half-way down the tower stair in front of it
    # (165, short of its door zone). The events: the bell from in front, the telescope from behind the desk, the ledger
    # beside the desk, the chimes from under them (every spot 100 and more from a floor edge or a hole in the floor).
    # THE TELESCOPE'S STAND POINT is the zone's south-east part, 444 from Ondine: her talk reach is about 400 and covers
    # the zone's north-west half (a press 396 from her got her lines, at 402 and 407 the telescope's; the blockout stood
    # at (750, -235), 411 from her, and the router stops up to 15 short)
    "bellloft": {"spots": [(300, -1740), (450, -1500), (730, -1080), (300, -800), (200, -150), (0, 50), (-480, -120),
                           (-740, -200), (-30, -600), (-150, -950), (-650, -1380), (-400, -1400), (-330, -1680)],
                 "events": [("bell", (-480, -1050), "north"), ("telescope", (760, -280), "north"),
                            ("ledger", (580, -660), "east"), ("chimes", (-760, -1050), "west")]},
    # the west landing's lip at its west end and its front (200), in front of the rail's first post (on the landing, south
    # of it) and behind it (the walk's first boards), down the plank walk (behind its rail, as anyone on the planks is)
    # low, against the ropes, and high, the west jump marker at the break, the surviving stringer's middle over the cleft
    # (0), the east jump marker on the shelf's prow, the bare shelf's lip and its middle, the east landing's back by the
    # cairn, its front (300) and its lip at the east end; the events from the east back: the cairn, the waxy plant, the
    # pegs, the Mist from the west landing's lip
    # (the lip spots stand 120 clear of a door's zone: at (-2350, -1340), 35 under the Flag Stair door's zone, the router
    # would not go; and the shelf's lip is taken east of the waxy plant's zone, which is nearly as wide as the shelf)
    "ledge": {"spots": [(-2140, -1350), (-1950, -1250), (-1880, -1200), (-1900, -1040), (-1736, -750), (-1520, -620), (-1142, -75),
                        (-1006, 80), (-550, 190), (-62, 108), (1000, -650), (915, -479), (1850, -760), (1750, -1250), (2250, -1340)],
              "events": [("cairn", (1850, -840), "north"), ("waxy_plant", (690, -335), "north"),
                         ("pegs", (-1505, -487), "north"), ("mist", (-2050, -1260), "south")]},
    # the saddle (400): its west end by the path in; the three markers (the Burmecians, the deserters, the boss); before
    # the shrine and at the thistle; east of the shrine under the cliff; the prow WEST of the two posts' line: its
    # south corner is closed (125 wide between the brow and the south post: a trap), on the bridge's line, by its bare north edge (beside the north
    # post); behind the blue rag's stick (front piece 12) on the saddle; the flight's top and half-way down it (200);
    # the shelf (0), its east tip, and the cleft's mouth, 190 short of its door zone; the events from the shelf up: the
    # pulley from under the prow, the cut bridge from the prow, the offerings, the flags.
    # NOT BETWEEN THE POSTS, NOR EAST OF THEM: the plan cuts a disc of 60 round each post and leaves a neck 100 wide
    # between them. A PLAYER walks through it to the prow's east end (288, -1069) and back out (held right, then left:
    # the art pass's probe, .harness-runs/20261210-145944-neck_probe), but this walk's ROUTER, once the walker stood in
    # the neck, could not plan him out again, twice (he stayed at (247, -1056) and every later walk and press failed)
    "shrine": {"spots": [(-1150, -1100), (-1000, -1050), (-200, -750), (70, -1040), (-550, -250), (-812, 90), (-110, 280),
                         (150, -1060), (150, -930), (-590, -1440), (-760, -1560), (-599, -1884), (100, -1750),
                         (380, -1810), (-333, -1570)],
               "events": [("pulley", (42, -1576), "east"), ("bridge", (90, -1050), "east"),
                          ("offerings", (-550, -20), "north"), ("flags", (-1100, 220), "north")]},
    # the near half's west front, its east end by the crack, the plank's middle over the crack, the far half's west and
    # east (clear of the lever's painted pixels), the far passage short of its door; the events: the procession and the
    # great bird on the back wall, the crack from its near lip, the feathers before the far mouth
    # then the art pass's: across the crack behind the hoist post (front piece 12) and before it on the near side, behind the
    # lever (front piece 11) and before it
    # (the crack is 1,160 across since the art pass: the plank's middle is (0, -22), its two ends are spots too)
    "windpipe": {"spots": [(-850, -1000), (700, -1040), (0, -22), (-550, 800), (400, 750), (1050, 1250),
                           (-110, -600), (110, 560), (330, 720), (150, -860), (330, -800), (330, -1200)],
                 "events": [("procession", (-590, 950), "north"), ("carving", (180, 1040), "north"),
                            ("crack", (700, -980), "north"), ("feathers", (760, 620), "north")]},
    # the Hen's floor (0): its west front by the mouth, the front lip's middle, the open middle where the Stormroc lands,
    # the back under the cliffs; half-way up the shelf (175), the east landing (350) short of its door; the events from
    # the east back: the great nest from the pillar's foot, the red nest from before its knuckle, the bones, the updraft
    # from the front lip
    # then the art pass's: just behind the ribcage (front piece 11) and before it clear of the bones' zone, before the knee
    # beside the mouth (front piece 10 now takes the knee's flank), under the great nest's ledge east of its zone
    "roost": {"spots": [(-1500, -1650), (-100, -2120), (600, -400), (-650, 0), (1930, -690), (2470, -790),
                        (-540, -1000), (-280, -1720), (-1460, -760), (1260, 60)],
              "events": [("great_nest", (950, 220), "north"), ("red_nest", (-1000, 140), "north"),
                         ("bones", (-650, -1450), "north"), ("updraft", (560, -2030), "south")]},
    # the rim (350) by the bridge end, half-way down the winch flight (175), the winch ledge (0), the path along the lip
    # behind the anchor post (front piece 10), half-way up the Watch Steps (575), the top landing (800) clear of the mirror
    # post; the events from the top down: the mirror and the windbreak on the top landing, the anchor post, the winch
    # then the art pass's: just behind the anchor post and on the rim's front before its line (not in the pocket
    # between the post and the front lip: the router did not come out of it), just behind the mirror post
    # (front piece 11) and just before it by the south kerb, and in the windbreak's lee east of the sentry
    "watch": {"spots": [(-300, -750), (20, -1250), (-200, -1800), (-560, 600), (350, -400), (1100, -700),
                        (-470, -830), (-180, -1085), (880, -700), (1060, -940), (1010, 290)],
              "events": [("mirror", (700, -880), "east"), ("windbreak", (960, 430), "north"),
                         ("anchor", (-320, -1000), "west"), ("winch", (-330, -1490), "north")]},
    # half-way up the ramp (150), the ramp's head (300), the forecourt's west under the shoulder, its east by the reed
    # screens, in the gateway between the posts short of its door zone, the front lip's east; the events along the
    # palisade from the west (the crest, the thistle plank, the watch platform), then the view from the front lip
    # then the art pass's: the forecourt's west edge beside the bare nose of rock (where a tier on the plan's line hid a
    # walker), the north-west corner in the ridge's shade beside the crest, the wall's foot under the watch platform,
    # and in the gateway just behind the wall's line, between the leaves (front pieces 10 and 11)
    "gate": {"spots": [(-390, -1710), (-150, -1400), (-600, -700), (1100, -900), (250, 120), (800, -1300),
                       (-420, -990), (-720, -110), (1150, -110), (250, 195)],
             "events": [("crest", (-650, -250), "north"), ("planks", (-340, -250), "north"),
                        ("platform", (1080, -250), "north"), ("view", (300, -1400), "south")]},
    # one level (0): the front-left under the cabin, the washing lines' corner, the drill square's west side, along the
    # hull's flank toward the bow, before the forge, up the path between the flag poles short of its door; then the art
    # pass's: just behind Mothie's barrel (front piece 10, on the front kerb's line: nobody can stand before it), the east
    # kerb north of the washing lines (not beside the one-armed soldier at (1350, -1800): the way past him by the kerb is
    # 106 wide, and the router gave up there once in two walks), the drill square's pebbles on its west side; the events
    # round the yard: the cabin's stern windows, the roster at the ribs' foot, the hull's flank, the spear rack and the
    # terraces from the east kerb
    "yard": {"spots": [(-1700, -2000), (1400, -2200), (-100, -800), (100, 1000), (700, 1150), (350, 1800),
                       (1080, -2290), (1480, -1250), (-420, -1250)],
             "events": [("stern_windows", (-1900, -1620), "north"), ("roster", (-823, -860), "north"),
                        ("hull", (-96, 383), "west"), ("spear_rack", (1560, 300), "east"),
                        ("terraces", (1560, -1150), "east")]},
    # the deck (0): the front-right by the stern, the front-left by the sword rack, the front-middle in the windows'
    # light, the west corridor between the stove and the table, the back-right by the desk, in the doorway short of its
    # door; the events: the map table and the stern windows at the front, the stove from the corridor, the orders box at
    # the desk (every spot clear of the stern stub's and the table's painted pixels)
    # the art pass's: the two speakers' spots before the table, behind the sea chest (front piece 12), in the west windows'
    # light at the stern, by the table's west end, east of the table
    "cabin": {"spots": [(520, -1630), (-700, -1500), (0, -1500), (-520, -970), (640, -900), (740, -1130),
                        (-30, -1400), (230, -1400), (-830, -1500), (-300, -1650), (-480, -1150), (420, -1250)],
              "events": [("map_table", (-240, -1390), "north"), ("stern_windows", (-490, -1640), "south"),
                         ("stove", (-575, -1120), "west"), ("orders_box", (430, -900), "north")]},
    # one level (-1400: the room stands low so the screen holds the whole tower), the low camera: the tip's front-left, the
    # front lip's middle, the front-right where the lip curves in to the path, the ladder's foot at the back edge, before
    # the crank, along the path short of its door; the events along the band: the logbook and the flags at the back edge,
    # the mirror from out on the floor, the view off the tip
    "tower": {"spots": [(-750, -1750), (150, -1800), (850, -1700), (-250, -760), (100, -950), (650, -1560), (950, -1300),
                        (-1000, -1150), (-520, -740), (560, -740), (480, -1850)],   # the art pass: the tip's edge, the back edge by the tower's leg and by the brazier, the front lip
              "events": [("logbook", (800, -900), "north"), ("flags", (-750, -900), "north"),
                         ("mirror", (-250, -1400), "north"), ("view", (-950, -1450), "west")]},
}
HEIGHT_TOL = 30.0
ARRIVE_TOL = 110.0


def prior_of(g, room):
    """The predicted button->world basis from the deployed script (the harness predicts stock fields only)."""
    from ff9mapkit import eventscan
    from ff9mapkit.content import movement
    eb = (Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "assets" / "resources" / "commonasset"
          / "eventengine" / "eventbinary" / "field" / "us" / f"EVT_{room.name}.eb.bytes").read_bytes()
    twist = eventscan.scan_control_twist(eb)
    return movement.key_move_basis(None if twist is None else twist[g._key_twist_operand()])


def walkmesh_of(g, room):
    from ff9mapkit.scene.bgi import BgiWalkmesh
    return BgiWalkmesh.from_file(Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "assets" / "resources"
                                 / "FieldMaps" / f"FBG_N11_{room.name}" / f"FBG_N11_{room.name}.bgi.bytes")


def registered_ids(g):
    """Every FieldScene id the game registers (each FF9CustomMap* folder's DictionaryPatch.txt)."""
    import re
    ids = set()
    for d in Path(g.game_path).glob("FF9CustomMap*"):
        f = d / "DictionaryPatch.txt"
        if f.is_file():
            ids |= {int(m) for m in re.findall(r"FieldScene (\d+)", f.read_text(encoding="utf-8", errors="replace"))}
    return ids


def flat_text(t):
    return " ".join(str(t).split())


def event_messages(room):
    """name -> the message of each [[event]] in the room's field.toml."""
    with open(room.toml, "rb") as fh:
        raw = tomllib.load(fh)
    return {e.get("name"): e.get("message", "") for e in raw.get("event", [])}


def scene_gates(room):
    """The story-flag bits that keep the room's first-entry scenes and its [[on_entry]] rows from playing: each one's
    ``requires_flag_clear``, resolved through the room's [[flag]] names, and its own once-flag (``flag``: the Flag
    Stair's S05 is a walk zone across the path, gated by nothing else). A wired scene takes control on entry or on a
    walk, so the walk sets these after New Game (HG_SCENES=1 keeps them clear and the walk then waits on the scene)."""
    with open(room.toml, "rb") as fh:
        raw = tomllib.load(fh)
    idx = {f.get("name"): f.get("index") for f in raw.get("flag", [])}
    bits = []
    for c in [*raw.get("cutscene", []), *raw.get("on_entry", [])]:
        for name in (c.get("requires_flag_clear"), c.get("flag")):
            if name is not None:
                bits.append(int(idx.get(name, name)))
    return bits


def door_flags(room):
    """door name -> (the flags it waits for, those that shut it, [(flag, the room's id it leads to once that is set)]), from
    the [[gateway]] rows of the room's field.toml. Of the rows whose flag is set the last wins. ``None`` among those that
    shut it: it is ``blocked`` and no flag opens it."""
    with open(room.toml, "rb") as fh:
        raw = tomllib.load(fh)
    idx = {f.get("name"): f.get("index") for f in raw.get("flag", [])}

    def bits(row, col):
        return [int(idx.get(row[col], row[col]))] if row.get(col) is not None else []
    return {gw.get("name"): (bits(gw, "requires_flag"), bits(gw, "requires_flag_clear") or
                             [None] * (bool(gw.get("blocked")) and gw.get("requires_flag") is None),
                             [(bits(row, "requires_flag")[0], int(row["to"])) for row in gw.get("later", [])])
            for gw in raw.get("gateway", [])}


def where(st):
    return (st.player_x, st.player_z)


def dist(a, b):
    if a[0] is None:
        return float("inf")
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def height_reading(g, st, plan, what):
    """The engine's player height against the plan's floor height under the player: (engine y, plan h). The engine
    reports the plan's height with the same sign (330 -> 330, 700 -> 700, the Signal Tower's -1400 -> -1400; all 162
    readings of the fourteen rooms' walks), so the check is |y - h|: a floor that came out flipped fails it."""
    y = st.player_y
    h = float(plan.floor_height(st.player_x, st.player_z)[0]) if st.player_x is not None else None
    ok = y is not None and h is not None and abs(y - h) <= HEIGHT_TOL
    g.check(ok, f"{what}: stands at the plan's floor height", f"engine y {y}, plan {h}")
    return y, h


def run(g):
    """HG_ROOM = one room key, or several joined by commas; HG_ONLY=doors walks only the doors."""
    keys = [k.strip() for k in os.environ.get("HG_ROOM", "lift").split(",") if k.strip()]
    only = os.environ.get("HG_ONLY", "")
    g.newgame()
    g.no_encounters(True)
    raised = set()
    for key in keys:
        walk_one(g, key, only, raised)


def keep_scenes_out(g, room, raised):
    """Set the flags that keep the room's first-entry scenes from playing. ``raised`` keeps count: they stay set."""
    for bit in scene_gates(room) if os.environ.get("HG_SCENES", "") != "1" else ():
        g.flag(bit, True)
        raised.add(bit)


def walk_one(g, key, only="", raised=None):
    raised = set() if raised is None else raised
    room = RM.Room(key)
    P = room.plan().P
    with open(room.scene_toml, "rb") as fh:
        sc = tomllib.load(fh)
    pl = sc.get("player", {})
    arr = {0: tuple(pl["spawn"])}
    for a in pl.get("arrival", []):
        arr[int(a["entrance"])] = tuple(a["pos"])
    report = {"room": key, "arrivals": [], "spots": [], "events": []}
    msgs = event_messages(room)
    keep_scenes_out(g, room, raised)                           # its first-entry scene would take control (S01 here)

    for ent in sorted(arr if only != "doors" else []):
        st = g.warp(room.id, entrance=ent)
        g.wait_frames(90)
        st = g.wait_control(timeout=20.0)
        d = dist(where(st), arr[ent])
        g.check(d <= ARRIVE_TOL, f"{key} e{ent}: stands on the plan's arrival", f"at {where(st)}, plan {arr[ent]}")
        y, h = height_reading(g, st, P, f"{key} e{ent}")
        report["arrivals"].append({"entrance": ent, "at": where(st), "plan": arr[ent], "off": round(d, 1), "y": y,
                                   "h": h, "model": st.player_model, "shot": str(g.shot(f"{key}-arrive-e{ent}"))})

    plan = SPOTS.get(key, {})
    prior = prior_of(g, room)
    wm = walkmesh_of(g, room)
    zones = [gw["zone"] for gw in sc.get("gateway", [])]      # never step into a door
    g.warp(room.id, entrance=0)
    g.wait_control(timeout=20.0)
    for i, (x, z) in enumerate(plan.get("spots", []) if only != "doors" else []):
        try:
            g.route_to(x, z, smooth=True, unstick=True, basis="prior", prior=prior, walkmesh=wm, avoid=zones, timeout=30.0)
        except Exception as err:                                   # noqa: BLE001 -- a short walk is still a reading
            g._log(f"{key} spot {i}: {err!r}")
        g.wait_frames(45)
        st = g.state
        d = dist(where(st), (x, z))
        g.check(d <= 120, f"{key}: walked to spot {i} {(x, z)}", f"at {where(st)}")
        y, h = height_reading(g, st, P, f"{key} spot {i}")
        report["spots"].append({"goal": [x, z], "at": where(st), "off": round(d, 1), "y": y, "h": h,
                                "shot": str(g.shot(f"{key}-spot{i}"))})

    for name, (x, z), face in (plan.get("events", []) if only != "doors" else []):
        try:
            g.route_to(x, z, smooth=True, unstick=True, basis="prior", prior=prior, walkmesh=wm, avoid=zones, timeout=30.0)
        except Exception as err:                                   # noqa: BLE001
            g._log(f"{key} event {name}: {err!r}")
        g.turn_in_place(face, 20)
        g.wait_frames(20)
        opened = g.interact()
        lines = g.advance() if opened is not None else []
        report["events"].append({"name": name, "at": where(g.state), "lines": lines,
                                 "shot": str(g.shot(f"{key}-event-{name}"))})
        want = flat_text(msgs.get(name, ""))[:40]
        got = flat_text(" ".join(lines))
        g.check(bool(want) and want in got, f"{key}: the {name} event answers a press with its own message",
                f"got {lines}, want it to start {want!r}")

    # ---- doors to rooms already in the game
    reg = registered_ids(g)
    gws = sc.get("gateway", [])
    flags_of = door_flags(room)
    report["doors"] = []

    def walk_door(gw, shuts, rows, up, told=""):
        """Through the door as it is while the flags ``up`` (and ``raised``) are set. ``told`` names this turn of it."""
        ent = int(gw["entrance"])

        def far():
            return next((to for bit, to in reversed(rows) if bit in up | raised), int(gw["to"]))

        def shut():
            return "shut" if None in shuts else "shut by then" if {*shuts} & (up | raised) else ""
        dst = None
        while dst != far() or shut():                          # a flag that keeps the far room's scene out may turn the door, or shut it
            dst = far()
            dkey = next((k for k in RM.ORDER if RM.ROOMS[k]["id"] == dst), None)
            why = shut() or ("not deployed" if dst not in reg else "no room of this zone" if dkey is None else "")
            if why:
                report["doors"].append({"name": gw["name"], "to": dst, "skipped": why, "flags": sorted(up)})
                g._log(f"{key} door {gw['name']}{told}: to {dst}, {why}, not walked")
                return
            droom = RM.Room(dkey)
            keep_scenes_out(g, droom, raised)                  # the far room's first-entry scene too (the Cloister's)
        with open(droom.scene_toml, "rb") as fh:
            dpl = tomllib.load(fh).get("player", {})
        land = {0: tuple(dpl["spawn"])}
        for a in dpl.get("arrival", []):
            land[int(a["entrance"])] = tuple(a["pos"])
        for bit in {*shuts, *(b for b, _to in rows)} - up - raised:   # a room behind another door may have set one as we came in
            g.flag(bit, False)
        g.warp(room.id, entrance=0)
        g.wait_control(timeout=20.0)
        goal = region_goal(wm, gw["zone"])
        others = [o["zone"] for o in gws if o is not gw]
        try:
            g.route_cross(goal[0], goal[1], expect=dst, walkmesh=wm, zone=gw["zone"], avoid=others, smooth=True,
                          unstick=True, basis="prior", prior=prior, timeout=40.0)
        except Exception as err:                                   # noqa: BLE001 -- judged below
            g._log(f"{key} door {gw['name']}{told}: {err!r}")
        st = g.wait_control(timeout=30.0)
        d = dist(where(st), land.get(ent, (1e9, 1e9)))
        g.check(st.field_id == dst and d <= ARRIVE_TOL,
                f"{key} door {gw['name']}{told}: lands in {droom.name} on its entrance-{ent} arrival",
                f"field {st.field_id}, at {where(st)}, arrival {land.get(ent)}")
        y, h = height_reading(g, st, droom.plan().P, f"{key} door {gw['name']}{told} -> {droom.name}")
        report["doors"].append({"name": gw["name"], "to": dst, "field": st.field_id, "at": where(st), "y": y, "h": h,
                                "flags": sorted(up), "shot": str(g.shot(f"{key}-door-{gw['name']}{told}".replace(" ", "-")))})

    for gw in gws:
        waits, shuts, rows = flags_of.get(gw["name"], ([], [], []))
        up = set()                                             # the flags set for this door alone
        for bit in waits:
            if bit not in raised:
                g.flag(bit, True)
                up.add(bit)
        walk_door(gw, shuts, rows, up)
        for bit, _to in rows:                                  # once more after each flag that turns it
            if bit not in up | raised:
                g.flag(bit, True)
                up.add(bit)
                walk_door(gw, shuts, rows, up, f" flag {bit}")
        for bit in up - raised:
            g.flag(bit, False)

    out = room.out / ("walk_doors.json" if only == "doors" else "walk.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
