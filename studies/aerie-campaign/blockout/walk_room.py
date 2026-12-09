"""Walk one Highgale Heights blockout room in the game with the test harness.

    py tools/play.py studies/aerie-campaign/blockout/walk_room.py          (HG_ROOM=lift by default)

For the room: every arrival in its scene.toml (warp there, a frame), each of the room's SPOTS below (walk there, a
frame), and each of its press EVENTS (walk into the zone, press, read the message). At every arrival and spot the
engine's own player height is checked against the plan's floor height there (planlib's FLOOR HEIGHT; 0 on a flat
room), so a raised floor the engine did not raise fails. It never walks through a door:
a door to a room not built yet leads to an unregistered id, which black-screens the game. Doors are the campaign
walk's job once both sides exist.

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

# per room: spots to walk to (x, z) and press events (name, stand-at (x, z), face)
SPOTS = {
    "lift": {"spots": [(500, -1350), (1050, 50), (510, 420)],
             "events": [("winch", (-255, -905), "north")]},
    # the top terrace up the upper flight, half-way up it, the middle terrace, half-way down the lower flight, the
    # path, and behind the edge pine (front piece 11)
    "flagstair": {"spots": [(-1000, 850), (-500, 500), (200, 200), (100, -650), (300, -1700), (-820, -1250)],
                  "events": [("flagpost", (-960, -250), "west")]},
    # the lower court's west front, half-way up the west flight, the middle court, the upper court (up the east
    # flight), half-way up the centre flight, the high ledges; the events from the top down
    "cloister": {"spots": [(-1300, -2050), (-900, -1450), (700, -800), (500, -150), (-250, 150), (-800, 650)],
                 "events": [("spear_rack", (-1600, 660), "north"), ("bell", (-1330, -380), "west"),
                            ("fognet", (-250, -1620), "north")]},
    # the front corners, up the east gap past the basin, the back strip east and west (along the alcoves), the west
    # gap by the west alcove; the events round the basin: the carving behind it, the slot window, the basin, the
    # guest's alcove
    "rainhall": {"spots": [(-600, -1450), (650, -1450), (785, 50), (500, 420), (-450, 420), (-780, 250)],
                 "events": [("carving", (0, 420), "north"), ("slot_window", (-770, -90), "west"),
                            ("rain_basin", (260, -330), "north"), ("bedroll", (800, -350), "east")]},
    # the floor (330): the front east by the cot, half-way down the tower stair (165, short of its door zone), back up
    # to the west middle between the bell and the stair rail, the back middle under the centre arch, the back east by
    # Ondine, the middle; the events: the bell from in front, the telescope from behind, the ledger at her table, the
    # chimes in the west arch (every spot clear of the rail's and the bell's painted pixels)
    "bellloft": {"spots": [(450, -1500), (-330, -1680), (-150, -950), (0, -50), (200, -150), (300, -800)],
                 "events": [("bell", (-480, -1050), "north"), ("telescope", (750, -235), "north"),
                            ("ledger", (580, -660), "east"), ("chimes", (-760, -1050), "west")]},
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


def where(st):
    return (st.player_x, st.player_z)


def dist(a, b):
    if a[0] is None:
        return float("inf")
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def height_reading(g, st, plan, what):
    """The engine's player height against the plan's floor height under him: (engine y, plan h). The engine's y may
    come either sign (its own frame); the check is on the size."""
    y = st.player_y
    h = float(plan.floor_height(st.player_x, st.player_z)[0]) if st.player_x is not None else None
    ok = y is not None and h is not None and abs(abs(y) - h) <= HEIGHT_TOL
    g.check(ok, f"{what}: stands at the plan's floor height", f"engine y {y}, plan {h}")
    return y, h


def run(g):
    key = os.environ.get("HG_ROOM", "lift")
    room = RM.Room(key)
    P = room.plan().P
    with open(room.scene_toml, "rb") as fh:
        sc = tomllib.load(fh)
    pl = sc.get("player", {})
    arr = {0: tuple(pl["spawn"])}
    for a in pl.get("arrival", []):
        arr[int(a["entrance"])] = tuple(a["pos"])
    report = {"room": key, "arrivals": [], "spots": [], "events": []}
    g.newgame()
    g.no_encounters(True)

    for ent in sorted(arr):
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
    for i, (x, z) in enumerate(plan.get("spots", [])):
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

    for name, (x, z), face in plan.get("events", []):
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
        g.check(bool(lines), f"{key}: the {name} event answers a press", f"{lines}")

    out = room.out / "walk.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
