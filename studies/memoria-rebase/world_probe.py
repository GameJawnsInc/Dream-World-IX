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
_ALL = {311: (-356, -1208), 856: (-533, -990), 650: (-1675, -994), 1300: (26, -1670), 2550: (190, 1535), 1700: (-233, -1643)}
import os  # noqa: E402

CANDIDATES = tuple((int(f), _ALL[int(f)]) for f in os.environ.get("WORLD_PROBE_FIELDS", "650").split(","))
RETURN_FIELD = 30801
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
                g.calibrate_axes()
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
        home = (g.state.world_x, g.state.world_z)
        for d in DIRECTIONS:
            try:
                p = g.world_probe(d, home=home)
                doc["walks"].append({"dir": d, **{k: p.get(k) for k in ("heading", "moved", "speed", "dy", "unsettled")}})
            except Exception as err:  # noqa: BLE001
                doc["walks"].append({"dir": d, "error": f"{type(err).__name__}: {str(err)[:200]}"})
        g.shot("world-walked")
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
        for wa, wb in zip(a["walks"], b["walks"]):
            if ("error" in wa) != ("error" in wb):
                diffs.append(f"walk {wa['dir']}: A={wa} B={wb}")
            elif "error" not in wa:
                ha, hb = wa.get("heading"), wb.get("heading")
                if (ha is None) != (hb is None) or (ha is not None and abs((ha - hb + 180) % 360 - 180) > 20):
                    diffs.append(f"walk {wa['dir']}.heading: A={ha} B={hb}")
                if (wa.get("moved") or 0) > 0 and (wb.get("moved") or 0) == 0 or (wb.get("moved") or 0) > 0 and (wa.get("moved") or 0) == 0:
                    diffs.append(f"walk {wa['dir']}.moved: A={wa.get('moved')} B={wb.get('moved')}")
    if a["back"] != b["back"]:
        diffs.append(f"back: A={a['back']} B={b['back']}")
    print(f"{len(diffs)} difference(s)")
    for d in diffs:
        print("  ", d)
    print("   A tries:", ta, "arrival:", a["arrival"])
    for w in a["walks"]:
        print("   A walk:", w)
    print("   A back:", a["back"])
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(compare(sys.argv[1], sys.argv[2]))
