"""Walk the deployed Hollowmere campaign in the real game: every arrival, every door, the hand-over, the boss.

    py tools/play.py studies/village-cave-campaign/blockout/walk_all.py

Deploy all eleven rooms first (tools/deploy_field.py <toml> --id <id> --name <NAME>), and relaunch once so
their DictionaryPatch lines register; the harness launches its own game, so a fresh run is that relaunch.

  A  ARRIVALS: warp to every entrance of every room. Check the room, that control comes back, and that the
     player stands within ARRIVE_TOL of the spot the plan put him on. Photograph each one.
  B  DOORS: for every [[gateway]], warp to the arrival nearest it, route over the room's OWN deployed
     walkmesh (.bgi) into the door's zone, and check the field it lands on and the spot there. 20 doors.
  C  THE HAND-OVER (HM_ELDER): enter carrying the stone. The scene must play, the room reload, and the
     flags end with stone_returned set and stone_taken clear.
  D  THE BOSS (HM_LAIR): walk north into the chamber; a battle must start. The run ends there (a New Game
     party cannot win it; the harness closes the game it launched).

Writes out/walk_all.json: every check's numbers and the frame each one took.
"""
import json
import math
import os
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402
from ff9mapkit.content.pathfind import region_goal  # noqa: E402
from ff9mapkit.scene.bgi import BgiWalkmesh  # noqa: E402

ARRIVE_TOL = 110.0                                     # the arrival spot vs where he stands once control is back
F_ELDER_QUEST, F_BOSS_DOWN, F_STONE_TAKEN, F_STONE_RETURNED = 8800, 8801, 8802, 8803
F_ELDER_WAITING = 8745
PHASES = os.environ.get("HM_PHASES", "ABCD")             # e.g. HM_PHASES=CD re-runs only the hand-over + boss
OUT = RM.OUT / ("walk_all.json" if PHASES == "ABCD" else f"walk_all_{PHASES}.json")


def scene_of(room):
    with open(room.scene_toml, "rb") as fh:
        sc = tomllib.load(fh)
    pl = sc.get("player", {})
    arr = {0: tuple(pl["spawn"])}
    for a in pl.get("arrival", []):
        arr[int(a["entrance"])] = tuple(a["pos"])
    doors = [{"name": g["name"], "to": int(g["to"]), "entrance": int(g["entrance"]), "zone": g["zone"]}
             for g in sc.get("gateway", [])]
    return arr, doors


def bgi_of(g, room):
    p = (Path(g.game_path) / "FF9CustomMap" / "StreamingAssets" / "assets" / "resources" / "FieldMaps"
         / f"FBG_N11_{room.name}" / f"FBG_N11_{room.name}.bgi.bytes")
    return BgiWalkmesh.from_file(p)


def centre(zone):
    return (sum(p[0] for p in zone) / len(zone), sum(p[1] for p in zone) / len(zone))


def settle(g, what):
    """Control back after an entry; sit through a once-only entry message if one plays."""
    try:
        return g.wait_control(timeout=10.0)
    except Exception:                                  # noqa: BLE001 -- an entry narration holds it
        try:
            lines = g.watch_cutscene(timeout=60.0, choices="default")
            g._log(f"{what}: entry scene: {lines!r}")
        except Exception as err:                       # noqa: BLE001
            g.check(False, f"{what}: control comes back", repr(err))
        return g.state


def enter_into_scene(g, field, entrance):
    """Warp to a room whose entry STARTS a cutscene: wait for the room, not for control (warp() would time out
    waiting for a control the scene holds on purpose)."""
    g.send(f"warp {int(field)} {int(entrance)} -1")
    return g.wait_for(lambda s: s.field_id == int(field), timeout=60.0, what=f"field {field} to load")


def where(st):
    return (st.player_x, st.player_z)


def dist(a, b):
    if a[0] is None or b is None:
        return float("inf")
    return math.hypot(a[0] - b[0], a[1] - b[1])


def run(g):
    report = {"arrivals": [], "doors": [], "handover": {}, "boss": {}}
    rooms = {k: RM.Room(k) for k in RM.ORDER}
    scenes = {k: scene_of(r) for k, r in rooms.items()}
    by_id = {r.id: k for k, r in rooms.items()}

    g.newgame()
    g.no_encounters(True)

    # ---- A: every arrival -------------------------------------------------------------------------------
    for k, r in (rooms.items() if "A" in PHASES else []):
        arr, _ = scenes[k]
        for ent in sorted(arr):
            st = g.warp(r.id, entrance=ent)
            g.check(st.field_id == r.id, f"{k} e{ent}: arrived in {r.id}", f"field {st.field_id}")
            g.wait_frames(90)
            st = settle(g, f"{k} e{ent}")
            d = dist(where(st), arr[ent])
            g.check(d <= ARRIVE_TOL, f"{k} e{ent}: stands on the plan's arrival",
                    f"at {where(st)}, plan {arr[ent]}, off by {d:.0f}")
            shot = str(g.shot(f"arrive-{k}-e{ent}"))
            report["arrivals"].append({"room": k, "entrance": ent, "at": where(st), "plan": arr[ent],
                                       "off": round(d, 1), "control": bool(st.control), "shot": shot})

    # ---- B: every door ----------------------------------------------------------------------------------
    g.flag(F_ELDER_QUEST, True)                         # the gate's road door and its gatekeeper read it
    g.flag(F_ELDER_WAITING, True)                       # keep the Elder's states consistent (state B)
    for k, r in rooms.items():
        arr, doors = scenes[k]
        wm = bgi_of(g, r)
        for door in (doors if "B" in PHASES else []):
            c = centre(door["zone"])
            ent = min(arr, key=lambda e: dist(arr[e], c))
            st = g.warp(r.id, entrance=ent)
            g.wait_frames(60)
            settle(g, f"{k}.{door['name']}")
            goal = region_goal(wm, door["zone"])
            rec = {"room": k, "door": door["name"], "from_entrance": ent, "goal": goal,
                   "to": door["to"], "entrance": door["entrance"]}
            if goal is None:
                g.check(False, f"{k}.{door['name']}: the door's zone is reachable", "no standable point in it")
                report["doors"].append(rec)
                continue
            avoid = [d["zone"] for d in doors if d is not door]
            try:
                walk = g.route_cross(goal[0], goal[1], expect=door["to"], avoid=avoid, walkmesh=wm,
                                     zone=door["zone"], smooth=True, unstick=True, timeout=40.0)
                rec["walk"] = {x: walk.get(x) for x in ("reached", "inside", "landed", "changed_to")}
            except Exception as err:                    # noqa: BLE001 -- one door's failure is a finding
                rec["error"] = repr(err)
                g.check(False, f"{k}.{door['name']}: walked through", repr(err))
            g.wait_frames(60)
            st = settle(g, f"{k}.{door['name']} landing")
            dk = by_id.get(st.field_id)
            g.check(st.field_id == door["to"], f"{k}.{door['name']}: lands in {door['to']}", f"in {st.field_id}")
            plan = scenes[dk][0].get(door["entrance"]) if dk else None
            d = dist(where(st), plan)
            g.check(d <= ARRIVE_TOL, f"{k}.{door['name']}: lands on entrance {door['entrance']}'s spot",
                    f"at {where(st)}, plan {plan}, off by {d:.0f}")
            rec.update({"landed_in": st.field_id, "at": where(st), "plan": plan, "off": round(d, 1),
                        "shot": str(g.shot(f"door-{k}-{door['name']}"))})
            report["doors"].append(rec)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")   # A+B kept if C/D raise

    # ---- C: the Elder's hand-over -----------------------------------------------------------------------
    if "C" in PHASES:
        g.flag(F_STONE_RETURNED, False)
        g.flag(F_STONE_TAKEN, True)
        enter_into_scene(g, rooms["elder"].id, 1)
        try:
            lines = g.watch_cutscene(timeout=120.0, choices="default")
        except Exception as err:                            # noqa: BLE001
            lines = [f"!! {err!r}"]
        g.wait_frames(120)
        st = settle(g, "hand-over")
        report["handover"] = {"lines": lines, "field": st.field_id, "at": where(st),
                              "shot": str(g.shot("handover-after"))}
        g.check(st.field_id == rooms["elder"].id, "hand-over: back in the Elder's house", f"field {st.field_id}")
        g.expect_flag(F_STONE_RETURNED, True)
        g.expect_flag(F_STONE_TAKEN, False)
        report["handover"]["flags"] = {"stone_returned": g.state.flag(F_STONE_RETURNED),
                                       "stone_taken": g.state.flag(F_STONE_TAKEN)}

    # ---- D: the boss wakes ------------------------------------------------------------------------------
    if "D" not in PHASES:
        return OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    g.flag(F_BOSS_DOWN, False)
    st = g.warp(rooms["lair"].id, entrance=1)
    g.wait_frames(60)
    settle(g, "lair")
    epoch = g.state.battle_epoch
    try:
        g.walk_to(0, -160, tolerance=90.0, max_bursts=30)
    except Exception as err:                            # noqa: BLE001 -- the cry takes control mid-walk
        g._log(f"walk into the chamber ended: {err!r}")
    try:
        bst = g.wait_battle(timeout=45.0, after_epoch=epoch)
        g.wait_frames(240)                                # past the swirl: the scene itself, not its fade-in
        units = [{k: u.get(k) for k in ("name", "player", "hp")} for u in (g.state.units() or [])]
        report["boss"] = {"battle": True, "units": units, "shot": str(g.shot("boss-battle"))}
        g.check(True, "boss: the battle starts")
    except Exception as err:                            # noqa: BLE001
        report["boss"] = {"battle": False, "error": repr(err), "at": where(g.state),
                          "shot": str(g.shot("boss-no-battle"))}
        g.check(False, "boss: the battle starts", repr(err))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    g._log(f"wrote {OUT}")
