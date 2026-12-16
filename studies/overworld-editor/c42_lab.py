"""Rung C42's lab: a beach added to a stock coast, in game (engine patch s178 + the landable water).

    $env:C42_PHASE = "look"; $env:C42_EXPECT = "none"    # the calibration, on an engine before s178
    py tools/play.py studies/overworld-editor/c42_lab.py --label c42-look-s177
    $env:C42_PHASE = "look"; $env:C42_EXPECT = "graft"   # on the s178 engine
    py tools/play.py studies/overworld-editor/c42_lab.py --label c42-look-s178
    $env:C42_PHASE = "boat"                               # s178 only
    py tools/play.py studies/overworld-editor/c42_lab.py --label c42-boat

THE DEPLOY it judges (made before the lab, kept for the owner's look): the July island-B beach (bank_lower + virgin_mint,
in game at real scale on a carried copy of this islet) written IN PLACE on stock block (10,18) with ``--graft-parts``
(its prefab has no Beach1/Sea1/Sea2: the Graft.txt sidecar names them) and ``:landable`` (the wash before it retagged
53, the standoff 55 within 12u to 54):

    world-transplant --mod-folder FF9CustomMap-world --cell 10,18 --donor 10,18 --in-place
      --bank-lower "674.0,-1168.4:7:0.75:3.6:along=666.9,-1168.6/681.1,-1168.2"
      --virgin-mint "666.9,-1168.6:681.1,-1168.2:3.6:4.4:pins=7,17:landable" --graft-parts

LOOK (both engines): the world by the stock route (c27_reach: scenario 4000, state 9000), teleport onto the new sand.
On an engine before s178 the Graft.txt is read by nobody: the block loads its own parts only, so no Beach1/Sea1/Sea2
file is ever loaded and no graft line is written (the calibration: the checks below can fail). On s178 the engine
grafts the three parts (one ``[ff9mapkit s178] ... grafted`` line each, and the override loader names each file).
Either way the player stands on sand (topograph 31) at the sand's height. Stills for the owner.

BOAT (s178): world state 9003 aboard the Blue Narciss (field 750's world exit at scenario 9500, the boat mode [190] = 7
and its position record [74..82] poked in the field first -- the July vehicle sessions' route, 750 standing in for the
retired bench 6603). Sail from open sea (57) 20u south at the beach, stop once the hull is on the wash, press Cancel.
THE CONTROL is the same beach deployed WITHOUT `:landable` (`--fresh`, same geometry and water parts; its wash reads 57/54
where the landable one reads 53): C42_EXPECT=refuse, Cancel must leave the party aboard. A first design sailed at the
islet's stock north cliff instead; the hull SLID round the islet and stopped in open sea, so that control proved nothing.

    $env:C42_PHASE = "boat"; $env:C42_EXPECT = "refuse"   # on the plain deploy
    $env:C42_PHASE = "boat"; $env:C42_EXPECT = "land"     # on the :landable deploy
    $env:C42_PHASE = "visit"                              # the owner's look: aboard off the beach, handed over armed
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from harness import HarnessError                                       # noqa: E402

_spec = importlib.util.spec_from_file_location("c27_reach", HERE / "c27_reach.py")
reach = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reach)
_spec = importlib.util.spec_from_file_location(
    "veh_lib", HERE.parent / "terrain-malleability" / "ingame" / "veh_lib.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

BLOCK = (10, 18)
SAND = (673.9, -1166.4)          # on the minted sand band (topograph 31, y ~2.4)
SAND_Y = (1.0, 3.2)
INLAND = (673.8, -1162.4)        # the grass behind it (y ~3.7): the stills' second station
GRAFTED = ("Beach1", "Sea1", "Sea2")
BOAT_SC = 9500                   # the cascade's 5990-10399 band -> WORLD03 = 9003; >= 9400 spawns the Narciss
BEACH_FROM = (674.7, -1188.4)    # open sea (57), 20u south of the beach chord
BEACH_BEARING = 92.1             # atan2: toward the beach (the chord's inward normal, +z)
NEAR_FOAM_Z = -1175.0            # the beach leg stops once the hull is on 53 this close to the foam (the getoff sweep
                                 # reaches 4.375u; the wash runs ~6-10u out, the foam ~2-4u)
LANDED_TOPO = {0, 30, 31}        # foot ground at the beach: grass, foam, sand
GRAFT = re.compile(r"\[ff9mapkit s178\] Block\[10\]\[18\]: grafted (\w+)")
LOADED = re.compile(r"\[WorldMeshOverride\] loaded 'WorldMap/Disc1/0_1/r18/Block\[10\]\[18\] (\w+)'")


class Log:
    """Memoria.log read from a mark (the c41 lab's)."""

    def __init__(self, g):
        self.g = g
        self.mark = self._path().stat().st_size

    def _path(self):
        p = self.g.engine_log()
        if p is None:
            raise HarnessError("no Memoria.log")
        return p

    def since(self) -> str:
        data = self._path().read_bytes()
        return data[self.mark:].decode("utf-8", "replace") if len(data) >= self.mark else data.decode("utf-8", "replace")


def world_live(g) -> dict:
    st = g.state
    return {"topo": st.world_topo, "area": st.world_area}


def here(g) -> dict:
    st = g.state
    return {"world": st.world_id, "x": st.world_x, "y": st.world_y, "z": st.world_z, "ctl": st.world_ctl,
            "scenario": st.scenario, **world_live(g)}


def look(g, out):
    expect = os.environ.get("C42_EXPECT", "graft").strip().lower()
    if expect not in ("graft", "none"):
        raise HarnessError("C42_EXPECT must be 'graft' (an s178 engine) or 'none' (the calibration, before s178)")
    log = Log(g)
    reach.run(g)
    g.no_encounters()
    text = log.since()
    grafted = sorted(set(GRAFT.findall(text)))
    loaded = sorted(set(LOADED.findall(text)))
    out["grafted"], out["loaded"] = grafted, loaded
    if expect == "graft":
        g.check(grafted == sorted(GRAFTED), "the engine grafted Beach1, Sea1 and Sea2 onto block (10,18)", str(grafted))
        g.check(all(p in loaded for p in GRAFTED), "the override loader read the three grafted parts' files", str(loaded))
    else:
        g.check(not grafted, "calibration: no graft line (this engine predates s178)", str(grafted))
        g.check(not any(p in loaded for p in GRAFTED),
                "calibration: the three graft-only files are never loaded (the block's prefab has no such parts)",
                str(loaded))
    g.check("Terrain" in loaded, "the block's own Terrain override loaded (the deploy is live)", str(loaded))
    g.teleport(*SAND)
    g.world_settle()
    g.wait_frames(30)
    h = here(g)
    out["sand"] = h
    g.check(h["y"] is not None and SAND_Y[0] <= h["y"] <= SAND_Y[1], f"the party stands at the sand's height",
            json.dumps(h))
    g.check(h.get("topo") == 31, "the ground under the party is sand (topograph 31)", json.dumps(h))
    g.shot("c42-sand")
    g.send("hold down 25", "wait 20")
    g.world_settle()
    out["sand_after_step"] = here(g)
    g.shot("c42-sand-step")
    g.teleport(*INLAND)
    g.world_settle()
    g.wait_frames(30)
    out["inland"] = here(g)
    g.shot("c42-inland")


def sail_at(g, start, bearing, rec, done=None):
    """Teleport the hull to `start`, turn it to `bearing`, hold forward until `done` (or until it stops making way --
    a hull meeting land SLIDES along it, so a stall alone is not enough: the first run slid round the islet's tip and
    sailed on north); -> the stop state."""
    V.tp(g, *start)
    hd = V.hull_steer(g, start, bearing, rec)
    rec["heading"] = hd
    V.tp(g, *start)
    res = V.hold_until(g, ["up"], measure=V.along(start[0], start[1], bearing), done=done, max_s=14.0)
    rec["hold"] = {"outcome": res.get("outcome"), "samples": len(res.get("samples") or [])}
    V.settle3(g)
    rec["stop"] = here(g)
    return rec["stop"]


def cancel_and_read(g, rec):
    g.press("cancel")
    g.wait_frames(90)
    V.settle3(g)
    rec["after_cancel"] = here(g)
    return rec["after_cancel"]


def board(g, out):
    """New Game -> field 750 with the boat's state poked -> out its world exit: aboard the Narciss on world 9003 at
    BEACH_FROM (open sea, 20u south of the beach)."""
    reach.run(g)
    g.no_encounters()
    g.world_warp(reach.BURMECIA, scenario=reach.SCEN)
    g.wait_frames(45)
    pokes = {0: BOAT_SC & 0xFF, 1: BOAT_SC >> 8, 190: 7, 191: 0}
    rec_bytes = {}
    # the record encoder, inline (veh_prep imports the stock reader): X int24, Y int16, Z int24, facing byte at 74
    def le(v, n):
        v = int(round(v)) & ((1 << (8 * n)) - 1)
        return [(v >> (8 * k)) & 0xFF for k in range(n)]
    for k, b in enumerate(le(BEACH_FROM[0] * 256, 3) + le(0, 2) + le(BEACH_FROM[1] * 256, 3) + [192]):
        rec_bytes[74 + k] = b
    pokes.update(rec_bytes)
    for i, v in pokes.items():
        g.poke(int(i), int(v))
    V.watch_bytes(g, sorted(pokes))
    g.wait_frames(6)
    back = V.read_bytes(g.state, sorted(pokes))
    out["field_readback"] = back
    ok = all(back.get(str(int(i))) == int(v) for i, v in pokes.items())
    g.check(ok, "pre-door: scenario 9500, the boat mode and its record read back in field 750", json.dumps(back))
    if not ok:
        raise HarnessError("refusing to load the world on a state that did not land (the July sessions' rule)")
    prior = g.key_prior(reach.BURMECIA)
    for attempt in range(3):
        try:
            g.calibrate_axes(hazards=[reach.EXIT21, reach.DOOR20], recalibrate=attempt > 0, prior=prior)
            break
        except HarnessError:
            if attempt == 2:
                raise
            g.wait_frames(90)
    g.walk_to(*reach.EXIT_GOAL, strict=False, halt_on_transition=True)
    g.wait_world(timeout=90)
    g.unwatch()
    g.no_encounters()
    V.settle3(g)
    arr = here(g)
    out["arrival"] = arr
    g.check(arr["world"] == 9003, "the exit loaded world state 9003 (the boat's)", json.dumps(arr))
    g.check(arr["ctl"] == 7, "aboard the Blue Narciss (travel mode 7)", json.dumps(arr))
    if arr["ctl"] != 7:
        raise HarnessError("not aboard: nothing to sail")


def boat(g, out):
    expect = os.environ.get("C42_EXPECT", "land").strip().lower()
    if expect not in ("land", "refuse"):
        raise HarnessError("boat: C42_EXPECT must be 'land' (the :landable deploy) or 'refuse' (the plain deploy)")
    board(g, out)
    # ONE leg, judged by the deploy: the same beach with and without `:landable` (same geometry, same water parts; the
    # wash reads 53 with it, 57/54 without -- c42/ab_wash in the study). Same start, same heading, same stop rule.
    leg = out.setdefault("beach", {})
    leg["expect"] = expect
    st = sail_at(g, BEACH_FROM, BEACH_BEARING, leg, done=lambda s: s.world_z is not None and s.world_z > NEAR_FOAM_Z)
    g.shot("c42-boat-beach")
    g.check(leg["hold"]["outcome"] == "done" and st["z"] is not None and st["z"] > NEAR_FOAM_Z,
            "the hull sailed up to the new beach's wash", json.dumps(st))
    if expect == "land":
        g.check(st.get("topo") == 53, "the water under the hull is landable (topograph 53)", json.dumps(st))
    else:
        g.check(st.get("topo") in (54, 57), "control: the plain wash is sailable, not landable (54/57)", json.dumps(st))
    after = cancel_and_read(g, leg)
    g.shot("c42-boat-after-cancel")
    if expect == "land":
        g.check(after["ctl"] == 0, "Cancel at the new beach: the party is on foot", json.dumps(after))
        g.check(after.get("topo") in LANDED_TOPO and after["z"] is not None and after["z"] > NEAR_FOAM_Z,
                "...standing on the beach", json.dumps(after))
    else:
        g.check(after["ctl"] == 7, "control: Cancel at the plain beach leaves the party aboard", json.dumps(after))


def visit(g, out):
    """THE OWNER'S LOOK: aboard, 20u off the new beach and facing it, then the game is handed over STILL ARMED (saves
    stay in the harness sandbox; ``--keep-open`` would disarm and hand the real save paths back, and this install
    autosaves) until it is closed by hand. Encounters stay off (memory only, the pause menu toggles them)."""
    board(g, out)
    leg = out.setdefault("visit", {})
    leg["heading"] = V.hull_steer(g, BEACH_FROM, BEACH_BEARING, leg)
    V.tp(g, *BEACH_FROM)
    V.settle3(g)
    leg["start"] = here(g)
    g.check(leg["start"]["ctl"] == 7, "aboard, off the new beach", json.dumps(leg["start"]))
    shot = str(g.shot("c42-visit-start"))
    mark = Path(os.environ.get("C42_MARK") or (g.run_dir / "handover.json"))
    mark.parent.mkdir(parents=True, exist_ok=True)
    raw = getattr(g.state, "raw", None) or {}
    mark.write_text(json.dumps({"at": leg["start"], "heading": leg["heading"], "shot": shot,
                                "save_sandboxed": raw.get("save_sandboxed"), "save_path": raw.get("save_path")},
                               indent=1, default=str), encoding="utf-8")
    (g.run_dir / "c42_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    g._log("the game is yours: saves stay in the harness sandbox while it is open. Close the game to end the run.")
    while g.proc is not None and g.proc.poll() is None:
        time.sleep(1.0)


def run(g):
    phase = os.environ.get("C42_PHASE", "look").strip().lower()
    out = {"phase": phase, "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        if phase == "look":
            look(g, out)
        elif phase == "boat":
            boat(g, out)
        elif phase == "visit":
            visit(g, out)
        else:
            raise HarnessError("C42_PHASE must be 'look', 'boat' or 'visit'")
    finally:
        (g.run_dir / "c42_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
