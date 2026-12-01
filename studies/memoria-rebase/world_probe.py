"""Does the world map load, walk and hand back to a field? An A/B instrument for an engine change.

    py tools/play.py studies/memoria-rebase/world_probe.py --instance C:\\gd\\ff9-inst\\host       # the current engine
    py studies/memoria-rebase/engine_root.py play --mods -- studies/memoria-rebase/world_probe.py   # the rebased one
    py studies/memoria-rebase/world_probe.py <run dir A> <run dir B>                               # compare

No deployed bench leads to the world, and the harness has no verb that enters it from a field, so this walks out of a
STOCK field's own world exit (world_exits.py lists the 63 that have one). It tries each candidate in order until one
puts the player on the world map, then records what the engine publishes there (the world id, the arrival position,
the vehicle), measures a walk in each direction from the arrival spot, takes frames, and returns to a field with the
world-to-field warp. Everything goes to ``world_probe.json``; the only assertions are "reached the world" and "came
back". Run it on both engines, REPEAT a side before believing a difference, and compare.
"""
import json
import sys
from pathlib import Path

# (field, the centre of its walk-in world exit) -- world_exits.py, simplest scripts first.
# ONE candidate per launch by default: a candidate that fails can leave the game in a scene (311's exit at story state
# zero leads into 312's cutscene, and no later warp got control back), so a list tried in one launch tests the first
# entry and then the wreckage. Name another with WORLD_PROBE_FIELDS=856,1300.
_ALL = {6603: (400, -1400), 311: (-356, -1208), 856: (-533, -990), 650: (-1675, -994), 1300: (26, -1670), 2550: (190, 1535), 1700: (-233, -1643)}
import os  # noqa: E402

CANDIDATES = tuple((int(f), _ALL[int(f)]) for f in os.environ.get("WORLD_PROBE_FIELDS", "6603").split(","))
# 6603 is the Farshore landing bench (studies/overworld-topography/west-seam-continent/landing.field.toml, deployed with
# --id 6603 --mod-folder FF9CustomMap-world): the terrain labs' route to the world. Its spawn stands ~193u from the
# walk-out zone, so the calibration is told the zone (terrain-malleability/ingame/veh_lib.py: EXIT_AT, DOOR).
HAZARDS = {6603: [[[285, -352], [875, -460], [424, -2944], [-166, -2836]]]}
RETURN_FIELD = 30801
# The world is 24 x 20 blocks of 64 units: x runs 0..1536, z runs 0..-1280 (the bench lands at 68, -444).
WORLD_W, WORLD_H, GRID_STEP, GRID_X0, GRID_Z0 = 1536, 1280, 96, 32, -32
LAND_ABOVE_SEA = 3.0
WALK_SPOTS = 4
DIRECTIONS = ("up", "right", "down", "left")


def _world(st):
    return {"ui": st.ui_state, "on_world": bool(st.on_world), "world": st.world_id, "vehicle": st.vehicle,
            "pos": [st.world_x, getattr(st, "world_y", None), st.world_z], "control": bool(st.control)}


def _greedy_exit(g, fid, cx, cz, rounds: int = 8) -> list:
    """Reach an exit with no axis basis: step each direction a little, keep the one that closed the most distance to the
    exit, hold it, repeat. Stops the moment the game leaves the field. Returns the directions it held."""
    def gone():
        s = g.state
        return s.field_id != fid or s.ui_state != "FieldHUD" or not s.control

    def dist():
        s = g.state
        return ((s.player_x - cx) ** 2 + (s.player_z - cz) ** 2) ** 0.5

    held = []
    for _ in range(rounds):
        best, gain = None, 15.0
        for d in DIRECTIONS:
            before = dist()
            g.walk(d, 6)
            g.wait_frames(8)
            if gone():
                return held + [d]
            if before - dist() > gain:
                best, gain = d, before - dist()
        if best is None:
            break
        g.walk(best, 40)
        g.wait_frames(10)
        held.append(best)
        if gone():
            break
    return held


def run(g):
    g.note("world_probe: reach the world map from a stock field, walk it, come back")
    g.newgame()
    g.no_encounters()            # a random battle mid-walk ended the first control run in BattleHUD
    doc = {"tries": [], "arrival": None, "walks": [], "back": None}
    reached = None
    for fid, (cx, cz) in CANDIDATES:
        row = {"field": fid}
        try:
            g.warp(fid, timeout=45)
            g.wait_frames(90)
            st = g.state
            row["at"] = {"field": st.field_id, "name": st.field_name, "control": bool(st.control),
                         "pos": [st.player_x, st.player_z]}
            g.shot(f"exit-{fid}")
            try:
                g.calibrate_axes(hazards=HAZARDS.get(fid, ()))
                g.walk_to(cx, cz, strict=False, halt_on_transition=True)
                row["how"] = "walk_to"
            except Exception as err:  # noqa: BLE001 -- a corridor has one free axis: calibration refuses it, rightly
                row["calibrate"] = f"{type(err).__name__}: {str(err)[:120]}"
                row["how"] = "greedy"
                row["steps"] = _greedy_exit(g, fid, cx, cz)
            g.wait_world(timeout=60)
            row["result"] = "world"
            reached = fid
        except Exception as err:  # noqa: BLE001 -- a refused candidate is a recorded observation
            row["result"] = f"{type(err).__name__}: {str(err)[:200]}"
        doc["tries"].append(row)
        if reached is not None:
            break
        if g.state.ui_state != "FieldHUD":
            break                                       # neither a field nor the world: stop rather than press blind
    g.check(reached is not None, "a stock field's world exit put the player on the world map", json.dumps(doc["tries"])[:400])
    if reached is not None:
        g.world_settle()
        doc["arrival"] = _world(g.state)
        g.shot("world-arrival")
        # THE HEIGHT MAP. The bench lands where the west-seam continent used to be: open sea since the world reset, and
        # a walker in the sea cannot move. So teleport over a coarse grid of the whole 24x20-block world and read the
        # height the engine publishes at each point. That is a fingerprint of the loaded world mesh in its own right,
        # and it says where the land is.
        sea = g.state.world_y
        grid = {}
        for gx in range(GRID_X0, WORLD_W, GRID_STEP):
            for gz in range(GRID_Z0, -WORLD_H, -GRID_STEP):
                try:
                    g.teleport(gx, gz, timeout=5)
                    g.wait_frames(6)
                    y = g.state.world_y
                    grid[f"{gx},{gz}"] = None if y is None else round(y, 1)
                except Exception as err:  # noqa: BLE001
                    grid[f"{gx},{gz}"] = f"{type(err).__name__}"
        doc["sea"] = sea
        doc["heights"] = grid

        def land(gx, gz):
            y = grid.get(f"{gx},{gz}")
            return isinstance(y, (int, float)) and sea is not None and y > sea + LAND_ABOVE_SEA

        inland = [(gx, gz) for gx in range(GRID_X0, WORLD_W, GRID_STEP) for gz in range(GRID_Z0, -WORLD_H, -GRID_STEP)
                  if land(gx, gz) and all(land(gx + dx, gz + dz) for dx, dz in
                                          ((GRID_STEP, 0), (-GRID_STEP, 0), (0, GRID_STEP), (0, -GRID_STEP)))]
        doc["inland"] = inland[:WALK_SPOTS]
        for gx, gz in inland[:WALK_SPOTS]:                # mountains are land too: try a few spots, record every one
            spot = {"at": [gx, gz], "walks": []}
            try:
                g.teleport(gx, gz, timeout=5)
                g.world_settle()
                home = (g.state.world_x, g.state.world_z)
                spot["y"] = g.state.world_y
                for d in DIRECTIONS:
                    try:
                        w = g.world_probe(d, home=home)
                        spot["walks"].append({"dir": d, **{k: w.get(k) for k in ("heading", "moved", "speed", "dy")}})
                    except Exception as err:  # noqa: BLE001
                        spot["walks"].append({"dir": d, "error": f"{type(err).__name__}: {str(err)[:160]}"})
                g.shot(f"world-land-{gx}-{-gz}")
            except Exception as err:  # noqa: BLE001
                spot["error"] = f"{type(err).__name__}: {str(err)[:160]}"
            doc["walks"].append(spot)
        g.check(any((w.get("moved") or 0) > 0 for s_ in doc["walks"] for w in s_.get("walks", [])),
                "the player walked somewhere on the world map", json.dumps(doc["walks"])[:500])
        try:
            g.world_warp(RETURN_FIELD)
            st = g.state
            doc["back"] = {"field": st.field_id, "name": st.field_name, "control": bool(st.control)}
        except Exception as err:  # noqa: BLE001
            doc["back"] = {"error": f"{type(err).__name__}: {str(err)[:200]}"}
        g.check(isinstance(doc["back"], dict) and doc["back"].get("field") == RETURN_FIELD,
                "the world-to-field warp came back to a field with control", json.dumps(doc["back"]))
        g.shot("back-in-field")
    out = Path(g.run_dir) / "world_probe.json"
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"[world_probe] {json.dumps(doc)[:900]}")


def compare(dir_a, dir_b, tol=64.0) -> int:
    a = json.loads((Path(dir_a) / "world_probe.json").read_text(encoding="utf-8"))
    b = json.loads((Path(dir_b) / "world_probe.json").read_text(encoding="utf-8"))
    diffs = []
    ta = [(t["field"], t["result"] if t["result"] == "world" else t["result"].split(":")[0]) for t in a["tries"]]
    tb = [(t["field"], t["result"] if t["result"] == "world" else t["result"].split(":")[0]) for t in b["tries"]]
    if ta != tb:
        diffs.append(f"tries: A={ta} B={tb}")
    if (a["arrival"] is None) != (b["arrival"] is None):
        diffs.append("arrival: reached the world on one side only")
    elif a["arrival"]:
        for k in ("ui", "on_world", "world", "vehicle", "control"):
            if a["arrival"][k] != b["arrival"][k]:
                diffs.append(f"arrival.{k}: A={a['arrival'][k]!r} B={b['arrival'][k]!r}")
        pa, pb = a["arrival"]["pos"], b["arrival"]["pos"]
        if any((x is None) != (y is None) or (x is not None and abs(x - y) > tol) for x, y in zip(pa, pb)):
            diffs.append(f"arrival.pos: A={pa} B={pb}")
        ha, hb = a.get("heights", {}), b.get("heights", {})
        off = [k for k in sorted(set(ha) | set(hb))
               if ha.get(k) != hb.get(k) and not (isinstance(ha.get(k), (int, float)) and isinstance(hb.get(k), (int, float))
                                                  and abs(ha[k] - hb[k]) <= 0.5)]
        if off:
            diffs.append(f"heights: {len(off)} of {len(ha)} grid points differ, e.g. {[(k, ha.get(k), hb.get(k)) for k in off[:5]]}")
        if a.get("inland") != b.get("inland"):
            diffs.append(f"inland spots: A={a.get('inland')} B={b.get('inland')}")
        for sa, sb in zip(a["walks"], b["walks"]):
            for wa, wb in zip(sa.get("walks", []), sb.get("walks", [])):
                tag = f"walk at {sa.get('at')} {wa['dir']}"
                if ("error" in wa) != ("error" in wb):
                    diffs.append(f"{tag}: A={wa} B={wb}")
                elif "error" not in wa:
                    h1, h2 = wa.get("heading"), wb.get("heading")
                    if (h1 is None) != (h2 is None) or (h1 is not None and abs((h1 - h2 + 180) % 360 - 180) > 20):
                        diffs.append(f"{tag}.heading: A={h1} B={h2}")
                    if ((wa.get("moved") or 0) > 0) != ((wb.get("moved") or 0) > 0):
                        diffs.append(f"{tag}.moved: A={wa.get('moved')} B={wb.get('moved')}")
    if a["back"] != b["back"]:
        diffs.append(f"back: A={a['back']} B={b['back']}")
    print(f"{len(diffs)} difference(s)")
    for d in diffs:
        print("  ", d)
    print("   A tries:", ta, "arrival:", a["arrival"])
    ys = [v for v in a.get("heights", {}).values() if isinstance(v, (int, float))]
    print(f"   A heights: {len(ys)} points, sea {a.get('sea')}, {sum(1 for v in ys if v > (a.get('sea') or 0) + LAND_ABOVE_SEA)} on land, max {max(ys) if ys else None}")
    for sp in a["walks"]:
        print("   A spot:", sp.get("at"), "y", sp.get("y"), [(w["dir"], w.get("heading"), w.get("moved")) for w in sp.get("walks", [])], sp.get("error", ""))
    print("   A back:", a["back"])
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(compare(sys.argv[1], sys.argv[2]))
