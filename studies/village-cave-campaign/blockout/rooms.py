"""The eleven rooms of the Hollowmere campaign: ids, cameras, doors, and where each one's files live.

This is the one place the campaign's TOPOLOGY lives. A room's ground plan (plans/<key>.py) says WHERE
its doors and arrival spots are; this file says WHICH room each door leads to and which entrance it
arrives by. wire.py joins the two into the room's scene.toml, so a door and the arrival it lands on can
never disagree.

    py studies/village-cave-campaign/blockout/rooms.py        # prints the room table and checks the graph

Ids 31600-31610 are dev-scratch slots (band 30000-32767). They were unregistered in every live mod
folder's DictionaryPatch.txt when the block was claimed; re-read the live registrations before deploying.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent            # studies/village-cave-campaign/
OUT = CAMPAIGN / "out"            # renders, cam.json, overlays (gitignored)

# --------------------------------------------------------------------------- cameras
# Each preset is a [camera] table, written verbatim into the room's scene.toml. EXT is the camera Vivi's
# house was rendered and played on (pitch 28, 5700, fov 34): its floor runs from about z -2640 on the
# bottom canvas row to z +1670 on row 160, and a person is 40 to 75 px tall. The game shows about half of
# the 448 rows at a time and follows the player, so the walkable floor belongs in the middle rows.
CAMERAS = {
    "ext": {"pitch": 28.0, "distance": 5700, "fov": 34.0},
    # twice the width; the view pans across it (proven in-game on a 768 x 448 field)
    "ext_wide": {"pitch": 28.0, "distance": 5700, "fov": 34.0, "range": [768, 448], "window_width": 384,
                 "scroll": {"enabled": True}},
    # Vivi's room: a cut-away interior, a little nearer
    "int": {"pitch": 27.0, "distance": 4500, "fov": 34.0},
    # caves look down more steeply, so the floor fills the frame and the ceiling is out of shot
    "cave": {"pitch": 36.0, "distance": 5000, "fov": 36.0},
}

# --------------------------------------------------------------------------- the rooms
# kind: what the Blender helpers stage (exterior = sun and sky, interior = cut-away, cave = rock shell).
# mood: real rooms the art pass should be judged against (brief.py --mood; bv_* are the tokens the Vivi
# study used for Black Mage Village, numbers are field ids from reference/field-manifest.tsv).
# exits: exit name -> (room key, the entrance it arrives by). Names match the plan's EXITS.
# arrivals: entrance -> the room and exit it comes FROM (checked against the exits, both ways).
ROOMS = {
    "square": {"id": 31600, "name": "HM_SQUARE", "title": "Black Lantern Village Square", "kind": "exterior",
               "camera": "ext_wide", "mood": ["bv_ent", "bv_csk", "bv_abr"],
               "exits": {"to_lane": ("lane", 1), "to_gate": ("gate", 1), "to_inn": ("inn", 1)}},
    "lane": {"id": 31601, "name": "HM_LANE", "title": "Black Lantern Village, Pond Lane", "kind": "exterior",
             "camera": "ext", "mood": ["bv_ent", "bv_csk", "bv_abr"],
             "exits": {"to_square": ("square", 1), "to_elder": ("elder", 1)}},
    "gate": {"id": 31602, "name": "HM_GATE", "title": "Black Lantern Village, North Gate", "kind": "exterior",
             "camera": "ext", "mood": ["bv_ent", "bv_csk", "bv_abr"],
             "exits": {"to_square": ("square", 2), "to_road": ("road", 1)}},
    "inn": {"id": 31603, "name": "HM_INN", "title": "The Lantern Inn", "kind": "interior",
            "camera": "int", "mood": ["bv_inn", "bv_wpn", "bv_csi"],
            "exits": {"to_square": ("square", 3)}},
    "elder": {"id": 31604, "name": "HM_ELDER", "title": "The Elder's House", "kind": "interior",
              "camera": "int", "mood": ["bv_inn", "bv_wpn", "bv_csi"],
              "exits": {"to_lane": ("lane", 2)}},
    "road": {"id": 31605, "name": "HM_ROAD", "title": "The Old Road", "kind": "exterior",
             "camera": "ext", "mood": [250, 255, 1451],
             "exits": {"to_gate": ("gate", 2), "to_trail": ("trail", 1)}},
    "trail": {"id": 31606, "name": "HM_TRAIL", "title": "Thornwood Trail", "kind": "exterior",
              "camera": "ext_wide", "mood": [250, 252, 256],
              "exits": {"to_road": ("road", 2), "to_mouth": ("mouth", 1)}},
    "mouth": {"id": 31607, "name": "HM_MOUTH", "title": "Thornwood, Cliff Hollow", "kind": "exterior",
              "camera": "ext", "mood": [253, 261, 701],
              "exits": {"to_trail": ("trail", 2), "to_hall": ("hall", 1)}},
    "hall": {"id": 31608, "name": "HM_HALL", "title": "Bellroot Cave, Glowworm Hall", "kind": "cave",
             "camera": "cave", "mood": [702, 703, 301],
             "exits": {"to_mouth": ("mouth", 2), "to_depths": ("depths", 1)}},
    "depths": {"id": 31609, "name": "HM_DEPTHS", "title": "Bellroot Cave, Root Stair", "kind": "cave",
               "camera": "cave", "mood": [703, 706, 1400],
               "exits": {"to_hall": ("hall", 2), "to_lair": ("lair", 1)}},
    "lair": {"id": 31610, "name": "HM_LAIR", "title": "Bellroot Cave, the Root Chamber", "kind": "cave",
             "camera": "cave", "mood": [707, 704, 308],
             "exits": {"to_depths": ("depths", 2)}},
}
ORDER = list(ROOMS)                      # the order of play, roughly: the village, the road, the cave


class Room:
    """One room: its registry row plus the paths of its files."""

    def __init__(self, key):
        r = ROOMS[key]
        self.key = key
        self.id, self.name, self.title, self.kind = r["id"], r["name"], r["title"], r["kind"]
        self.camera = dict(CAMERAS[r["camera"]])
        self.camera_preset = r["camera"]
        self.mood = list(r["mood"])
        self.exits = dict(r["exits"])
        self.dir = CAMPAIGN / self.name                         # the campaign member's folder
        self.toml = self.dir / f"{self.name.lower()}.field.toml"  # logic: hand-written
        self.scene_toml = self.dir / f"{self.name.lower()}.scene.toml"  # placement: written by wire.py
        self.art = self.dir / "art"
        self.out = OUT / key
        self.plan_py = HERE / "plans" / f"{key}.py"
        self.scene_py = HERE / "scenes" / f"{key}.py"

    @property
    def range(self):
        return tuple(self.camera.get("range", (384, 448)))

    def kit_camera(self):
        """The engine camera this room's [camera] table builds (the kit's own resolver)."""
        import sys
        sys.path.insert(0, str(CAMPAIGN.parents[1] / "ff9mapkit"))
        from ff9mapkit import build
        scrolling = bool(self.camera.get("scroll", {}).get("enabled"))
        return build._resolve_one_camera(None, self.camera, scrolling)

    def plan(self):
        """This room's ground plan module (plans/<key>.py)."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(f"plan_{self.key}", self.plan_py)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def room(key):
    return Room(key)


def by_id(fid):
    return next(Room(k) for k, r in ROOMS.items() if r["id"] == fid)


def from_argv(argv, default=None):
    """The room named by ``--room <key>`` in an argument list."""
    if "--room" in argv:
        return Room(argv[argv.index("--room") + 1])
    if default is None:
        raise SystemExit("--room <key> is required: one of " + ", ".join(ROOMS))
    return Room(default)


def incoming(key):
    """entrance -> (source room, exit name) for every door that arrives in ``key``."""
    got = {}
    for src, r in ROOMS.items():
        for ex, (dst, ent) in r["exits"].items():
            if dst == key:
                if ent in got:
                    raise ValueError(f"{key}: entrance {ent} is written by both {got[ent]} and {(src, ex)}")
                got[ent] = (src, ex)
    return got


def check_graph():
    """Every door has a way back, and no two doors into a room share an entrance number."""
    problems = []
    for key, r in ROOMS.items():
        try:
            inc = incoming(key)
        except ValueError as e:
            problems.append(str(e))
            continue
        if 0 in inc:
            problems.append(f"{key}: entrance 0 is the default spawn (New Game, debug warp); no door may write it")
        for ex, (dst, _ent) in r["exits"].items():
            if dst not in ROOMS:
                problems.append(f"{key}.{ex}: leads to an unknown room {dst!r}")
            elif not any(d2 == key for d2, _ in ROOMS[dst]["exits"].values()):
                problems.append(f"{key}.{ex}: {dst} has no door back to {key}")
    ids = [r["id"] for r in ROOMS.values()]
    if len(set(ids)) != len(ids):
        problems.append("two rooms share a field id")
    return problems


if __name__ == "__main__":
    for k in ORDER:
        r = Room(k)
        inc = incoming(k)
        print(f"{r.id}  {r.name:10s} {r.kind:9s} {r.camera_preset:9s} {r.title}")
        for ex, (dst, ent) in r.exits.items():
            print(f"         exit {ex:10s} -> {ROOMS[dst]['name']} entrance {ent}")
        for ent, (src, ex) in sorted(inc.items()):
            print(f"         entrance {ent} <- {ROOMS[src]['name']}.{ex}")
    p = check_graph()
    print("graph:", "OK" if not p else "\n  ".join(["PROBLEMS"] + p))
