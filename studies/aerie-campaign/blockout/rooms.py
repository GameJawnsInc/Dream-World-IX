"""The fourteen rooms of the Highgale Heights campaign: ids, cameras, doors, and where each one's files live.

The same registry shape as Black Lantern Village's (../../village-cave-campaign/blockout/rooms.py), whose
pipeline tools this campaign runs unchanged through hm.py: they import ``rooms``, and hm.py makes that THIS file.

    py studies/aerie-campaign/blockout/rooms.py        # prints the room table and checks the graph

Ids 31700-31713 are dev-scratch slots (band 30000-32767), unregistered in every live mod folder when the plan
claimed them; re-read the live registrations before deploying. The four later-state rooms (31714-31717) join this registry
when they are built, each with ``"state_of": "<its base room>"``; until then they and the two battles (31720-31721) are
planned in ../zone.toml (README, *The rooms*).
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent            # studies/aerie-campaign/
OUT = CAMPAIGN / "out"            # renders, cam.json, overlays (gitignored)

# --------------------------------------------------------------------------- cameras
# Black Lantern Village's four presets, and two new ones (README, *Checks before the blockout*, 3): the owner
# asked for one or two low or high shots. Both were proven in the game on numbered test art before use.
CAMERAS = {
    "ext": {"pitch": 28.0, "distance": 5700, "fov": 34.0},
    "ext_wide": {"pitch": 28.0, "distance": 5700, "fov": 34.0, "range": [768, 448], "window_width": 384,
                 "scroll": {"enabled": True}},
    "int": {"pitch": 27.0, "distance": 4500, "fov": 34.0},
    "cave": {"pitch": 36.0, "distance": 5000, "fov": 36.0},
    # HIGH: looking down. FF9's own steepest field camera is ~49.6.
    "high": {"pitch": 48.0, "distance": 5700, "fov": 34.0},
    # LOW: near the ground, looking across. It must stand FAR back with a long lens: at 4500 / fov 42.2 the
    # floor's front came within ~1500 of the camera and the engine clipped the player out there.
    "low": {"pitch": 6.0, "distance": 9000, "fov": 22.0},
}

# --------------------------------------------------------------------------- the rooms
# kind: what the Blender helpers stage (exterior = sun and sky, interior = cut-away, cave = rock shell).
# mood: real rooms the art pass is graded against (brief.py --mood): chosen by eye for light and colour in the
# brief, studies/aerie-campaign/brief/STYLE.md, *The real rooms each room is graded against*.
# exits: exit name -> (room key, the entrance it arrives by). Names match the plan's EXITS.
ROOMS = {
    # ---- the Cloister of Nine Bells (Burmecian end)
    "lift": {"id": 31700, "name": "HG_LIFT", "title": "Highgale Heights, the Lift Landing", "kind": "exterior",
             "camera": "high", "mood": [455, 2300, 851],
             "exits": {"to_cloister": ("cloister", 1)}},
    "cloister": {"id": 31701, "name": "HG_CLOISTER", "title": "The Cloister of Nine Bells", "kind": "exterior",
                 "camera": "ext_wide", "mood": [851, 1058, 455],
                 "exits": {"to_lift": ("lift", 1), "to_rainhall": ("rainhall", 1), "to_bellloft": ("bellloft", 1),
                           "to_flagstair": ("flagstair", 1)}},
    "rainhall": {"id": 31702, "name": "HG_RAINHALL", "title": "The Cloister of Nine Bells, the Rain Hall",
                 "kind": "interior", "camera": "int", "mood": [707, 1059, 766],
                 "exits": {"to_cloister": ("cloister", 2)}},
    "bellloft": {"id": 31703, "name": "HG_BELLLOFT", "title": "The Cloister of Nine Bells, the Bell Loft",
                 "kind": "interior", "camera": "int", "mood": [705, 1059, 502],
                 "exits": {"to_cloister": ("cloister", 3)}},
    # ---- the Gale Walk
    "flagstair": {"id": 31704, "name": "HG_FLAGSTAIR", "title": "The Gale Walk, the Flag Stair", "kind": "exterior",
                  "camera": "ext", "mood": [455, 851, 1500],
                  "exits": {"to_cloister": ("cloister", 4), "to_ledge": ("ledge", 1)}},
    "ledge": {"id": 31705, "name": "HG_LEDGE", "title": "The Gale Walk, the Long Ledge", "kind": "exterior",
              "camera": "ext_wide", "mood": [455, 456, 1500],
              "exits": {"to_flagstair": ("flagstair", 2), "to_shrine": ("shrine", 1)}},
    "shrine": {"id": 31706, "name": "HG_SHRINE", "title": "The Gale Walk, the Offering Shrine", "kind": "exterior",
               "camera": "ext", "mood": [455, 851, 456],
               "exits": {"to_ledge": ("ledge", 2), "to_windpipe": ("windpipe", 1)}},
    "windpipe": {"id": 31707, "name": "HG_WINDPIPE", "title": "The Gale Walk, the Windpipe", "kind": "cave",
                 "camera": "cave", "mood": [703, 707, 705],
                 "exits": {"to_shrine": ("shrine", 2), "to_roost": ("roost", 1)}},
    "roost": {"id": 31708, "name": "HG_ROOST", "title": "The Gale Walk, the Roost", "kind": "exterior",
              "camera": "ext_wide", "mood": [455, 853, 456],
              "exits": {"to_windpipe": ("windpipe", 2), "to_watch": ("watch", 1)}},
    "watch": {"id": 31709, "name": "HG_WATCH", "title": "The Gale Walk, the Watch Steps", "kind": "exterior",
              "camera": "ext_wide", "mood": [455, 800, 856],
              "exits": {"to_roost": ("roost", 2), "to_gate": ("gate", 1)}},
    # ---- Thistle Spur (Alexandrian end)
    "gate": {"id": 31710, "name": "HG_GATE", "title": "Thistle Spur, the Spur Gate", "kind": "exterior",
             "camera": "ext", "mood": [856, 801, 501],
             "exits": {"to_watch": ("watch", 2), "to_yard": ("yard", 1)}},
    "yard": {"id": 31711, "name": "HG_YARD", "title": "Thistle Spur, the Drill Yard", "kind": "exterior",
             "camera": "ext_wide", "mood": [856, 801, 350],
             "exits": {"to_gate": ("gate", 2), "to_cabin": ("cabin", 1), "to_tower": ("tower", 1)}},
    "cabin": {"id": 31712, "name": "HG_CABIN", "title": "Thistle Spur, the Captain's Quarters", "kind": "interior",
              "camera": "int", "mood": [52, 502, 357],
              "exits": {"to_yard": ("yard", 2)}},
    "tower": {"id": 31713, "name": "HG_TOWER", "title": "Thistle Spur, the Signal Tower", "kind": "exterior",
              "camera": "low", "mood": [505, 456, 501],
              "exits": {"to_yard": ("yard", 3)}},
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


def base(key):
    """The room itself, or the room it is a later state of."""
    return ROOMS[key].get("state_of", key)


def incoming(key):
    """entrance -> (source room, exit name) for every door that arrives in ``key``. A door into a room is also a door into what
    the room becomes (a ``later`` row in the field.toml turns it). A room and its later states may use one entrance between
    them (a player only ever comes from the one that is there); two doors of one room may not."""
    got = {}
    for src, r in ROOMS.items():
        for ex, (dst, ent) in r["exits"].items():
            if dst == key or (dst == base(key) and base(src) != dst):
                if ent in got and (got[ent][0] == src or base(got[ent][0]) != base(src)):
                    raise ValueError(f"{key}: entrance {ent} is written by both {got[ent]} and {(src, ex)}")
                got.setdefault(ent, (src, ex))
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
            elif not any(base(d2) == base(key) for d2, _ in ROOMS[dst]["exits"].values()):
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
