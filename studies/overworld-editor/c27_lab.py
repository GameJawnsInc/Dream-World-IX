"""Rung C27: "Show in game" with no bench field -- the in-place world reload (memoria-patch s170), proven in game.

    py studies/overworld-editor/c27_lab.py site      # the lab's disc: the flattest stock block no folder overrides
    py studies/overworld-editor/c27_lab.py build     # the raise into a lab draft; the registered predictions
    py studies/overworld-editor/c27_lab.py run       # in game, R0-R4 below; ends with the game closed and the edit reverted

WHY. "Show in game" (tools/world_reload.py) made the running game re-read the world by a round trip through bench
field 6603. The 2026-11-08 world reset took 6603 with it, so every Show in game since then refused, or leaned on
whichever arc had re-deployed a 6603 (the co-op benches' FARSHORE). s170 gives the harness the ~ menu's own
"Reload overworld on state", onto the world state the game is on: the WorldMap scene rebuilds and re-reads every
loose block override (dcec389e) with no field visit.

THE EDIT. One stamp of the Reshape card's verb, `world-terrain --raise AMOUNT --radius RADIUS` at AT, disc 1 and
disc 4's own ground (the card's two calls), into a LAB draft (out/c27_lab/drafts: never the World tab's own draft).
The disc sits inside one block whose Terrain no FolderNames folder overrides, so the edit and its revert touch only
that block, and the revert leaves stock (no override file) behind.

THE ROUTE TO THE WORLD (c27_reach.py, stock only, so no reset can take it): New Game -> field 750 at scenario 4000 ->
its world exit (terrain round 3's route) -> encounters off. The game is left open, disarmed, so tools/world_reload.py
and tools/world_teleport.py attach to it exactly as the World tab's jobs do.

REGISTERED PREDICTIONS (c27_prep.json, written by `build` before `run`; tolerance TOL):
  R0 teleport to C before the promote: the party stands at the live ground (stock);
  R1 THE CONTROL: promoted, teleported to C again with NO reload: still the old ground (the engine reads the files only
     when the world loads -- without this, R2 could not be credited to the reload);
  R2 tools/world_reload.py C: the party stands on the raised ground (the draft's height); Memoria.log gains s170's
     "harness world reload -> <world>" line and a "[WorldMeshOverride] loaded" line for the edited disc-1 block from
     the live folder; the world state and the ScenarioCounter are what they were;
  R3 tools/world_reload.py O (4u outside the rim): the ground there is where it was;
  R4 reverted (world-promote --revert), tools/world_reload.py C: the old ground again, and no "loaded" line names
     the block (stock, no override).
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_lab as C1                                                    # noqa: E402  (the paths, the ground probe)
import c2_lab as C2                                                    # noqa: E402  (the shell steps, the promote)
import c5u_lab as U                                                    # noqa: E402  (the world hash, the kit call)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE = "FF9CustomMap-world"
RADIUS, AMOUNT = 14.0, 4.0
AT: tuple | None = None                                                # set from `site` (see SITE below)
OUT = HERE / "out" / "c27_lab"
PREP = HERE / "out" / "c27_prep.json"
RESULT = HERE / "out" / "c27_result.json"
SITE_JSON = HERE / "out" / "c27_site.json"
TOL = 0.15
COMPASS = {"N": 90, "E": 0, "S": 270, "W": 180}


def _sites():
    from ff9mapkit.world import render as R
    names = [p.name for p in R.game_stack(GAME)]
    return names, R.RenderSite(cells=(), disc=1, game=GAME, stack=tuple(GAME / n for n in names))


def _points(at) -> dict:
    """C, the four half-radius points, the four points 4u outside the rim (a walker's offset from the lattice)."""
    pts = {"C": (at[0] + 0.37, at[1] - 0.29)}
    for k, a in COMPASS.items():
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts["H" + k] = (at[0] + 0.5 * RADIUS * c + 0.37, at[1] + 0.5 * RADIUS * s - 0.29)
        pts["O" + k] = (at[0] + (RADIUS + 4.0) * c + 0.37, at[1] + (RADIUS + 4.0) * s - 0.29)
    return pts


def site():
    """Every block's centre, judged: stock Terrain (no FolderNames folder holds a Terrain override for it, on disc 1
    or disc 4), not one of the 26 story-switched cells, and all nine probes walkable Terrain of the centre's tile kind.
    The flattest wins (the nine probes' height spread)."""
    from ff9mapkit.world import render as R
    from ff9mapkit.world.forms import SWITCHABLE
    names, live = _sites()
    roots = R.game_stack(GAME)
    found = []
    t0 = time.time()
    for by in range(20):
        for bx in range(24):
            if (bx, by) in SWITCHABLE:
                continue
            held = [str(r.name) for r in roots for disc in (1, 4)
                    if (r / "FF9_Data" / "WorldMap" / f"Disc{disc}" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh").is_file()]
            if held:
                continue
            at = (bx * 64 + 32.0, -(by * 64 + 32.0))
            pts = _points(at)
            c = C1._ground(live, *pts["C"], names)
            if c.get("part") != "Terrain" or not c.get("walkable"):
                continue
            gs = {k: C1._ground(live, x, z, names) for k, (x, z) in pts.items()}
            if not all(g.get("part") == "Terrain" and g.get("walkable") and g.get("topograph") == c.get("topograph")
                       for g in gs.values()):
                continue
            ys = [g["stand_y"] for g in gs.values()]
            found.append({"block": [bx, by], "at": list(at), "spread": round(max(ys) - min(ys), 3),
                          "y": round(c["stand_y"], 3), "topograph": c.get("topograph")})
    found.sort(key=lambda f: (f["spread"], f["block"]))
    SITE_JSON.parent.mkdir(parents=True, exist_ok=True)
    SITE_JSON.write_text(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "stack": names, "found": found},
                                    indent=1), encoding="utf-8")
    print(f"{len(found)} stock blocks pass, scanned in {time.time() - t0:.0f} s; the flattest:")
    for f in found[:8]:
        print(f"  block {f['block']} centre {f['at']}: spread {f['spread']}, y {f['y']}, topograph {f['topograph']}")
    print(f"-> {SITE_JSON}")


def _at() -> tuple:
    if AT is not None:
        return AT
    best = json.loads(SITE_JSON.read_text(encoding="utf-8"))["found"][0]
    return tuple(best["at"])


def build():
    from ff9mapkit.world import draft as D, render as R
    at = _at()
    if OUT.exists():
        shutil.rmtree(OUT)
    names, live = _sites()
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts")
    a = f"{at[0]:g},{at[1]:g}"
    argvs = [["--game", str(GAME), "world-terrain", "--mod-folder", str(draft), "--at", a, "--radius", f"{RADIUS:g}",
              "--raise", f"{AMOUNT:g}"],
             ["--game", str(GAME), "world-terrain", "--mod-folder", str(draft), "--at", a, "--radius", f"{RADIUS:g}",
              "--raise", f"{AMOUNT:g}", "--disc", "4", "--skip-mirror"]]
    for argv in argvs:
        U._kit(argv)
    edits = D.edits(draft)
    bx, by = int(at[0] // 64), int(-at[1] // 64)
    print(f"the draft edited {len(edits)}: {edits}")
    assert edits and all(e.endswith(f"Block[{bx}][{by}] Terrain.ff9mesh") for e in edits), edits
    assert {e.split("/")[2] for e in edits} == {"Disc1", "Disc4"}, "a reshape's draft holds both discs"
    with_draft = R.RenderSite(cells=(), disc=1, game=GAME, stack=tuple(draft if n == SOURCE else GAME / n for n in names))
    dnames = [draft.name if n == SOURCE else n for n in names]
    targets = []
    for key, (x, z) in _points(at).items():
        g, w = C1._ground(with_draft, x, z, dnames), C1._ground(live, x, z, names)
        targets.append({"key": key, "x": round(x, 2), "z": round(z, 2), "predict_y": g["stand_y"],
                        "live_y": w["stand_y"], "rise": round(g["stand_y"] - w["stand_y"], 3),
                        "walkable": g.get("walkable"), "part": g.get("part")})
    by_key = {t["key"]: t for t in targets}
    for t in targets:
        print(f"  {t['key']:>2} at {t['x']}, {t['z']}: today y {t['live_y']:.3f}, with the draft y "
              f"{t['predict_y']:.3f} (rise {t['rise']:+.3f})")
    assert 0.6 * AMOUNT <= by_key["C"]["rise"] <= AMOUNT + 1e-6, by_key["C"]
    assert all(abs(by_key["O" + k]["rise"]) <= 1e-6 for k in COMPASS), "the ground outside the rim moved"
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "draft": str(draft), "at": list(at), "block": [bx, by],
           "radius": RADIUS, "amount": AMOUNT, "argvs": argvs, "edits": edits, "stack": names, "tolerance": TOL,
           "targets": targets}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _last_json(r) -> dict:
    for line in reversed((r.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                return {"unparsed": line}
    return {"rc": r.returncode, "out": (r.stdout or "")[-600:], "err": (r.stderr or "")[-600:]}


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    log = GAME / "Memoria.log"
    tg = {t["key"]: t for t in prep["targets"]}
    C, O = (tg["C"]["x"], tg["C"]["z"]), (tg["OS"]["x"], tg["OS"]["z"])
    bx, by = prep["block"]
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}, "logs": {}}

    def log_mark():
        return log.stat().st_size if log.is_file() else 0

    def log_since(mark):
        text = log.read_bytes()[mark:].decode("utf-8", "replace") if log.is_file() else ""
        return [ln.strip() for ln in text.splitlines()
                if "[ff9mapkit s170]" in ln or ("WorldMeshOverride" in ln and f"Block[{bx}][{by}]" in ln)]

    def step(key, tool, at):
        mark = log_mark()
        r = C2._sh([py, f"tools/{tool}.py", f"{at[0]:.2f}", f"{at[1]:.2f}", "--shot", f"c27-{key}"], 600)
        rec["steps"][key] = _last_json(r)
        rec["logs"][key] = log_since(mark)
        s = rec["steps"][key]
        print(f"{key}: {tool} -> y {s.get('world_y')} world {s.get('world')} scenario {s.get('scenario')} "
              f"seconds {s.get('seconds')} error {s.get('error')}")
        for ln in rec["logs"][key]:
            print("   log:", ln[:160])

    r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c27-reach"], 900)
    rec["reach_rc"] = r.returncode
    try:
        if r.returncode == 0:
            step("R0-before", "world_teleport", C)
            rec["promote"] = C2._promote(prep)
            if rec["promote"]["rc"] == 0:
                step("R1-control", "world_teleport", C)
                step("R2-reload", "world_reload", C)
                step("R3-outside", "world_reload", O)
                rec["revert"] = C2._promote(prep, "--revert")
                step("R4-reverted", "world_reload", C)
    finally:
        if (rec.get("promote") or {}).get("rc") == 0 and "revert" not in rec:
            rec["revert"] = C2._promote(prep, "--revert")      # never leave the lab's raise live
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c27-quit"], 300)
        rec["quit_rc"] = q.returncode                          # 1 = "proved-nothing": the quit run records no checks
        for _ in range(30):                                    # so the quit is judged by the process being gone
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    def y(key):
        return (rec["steps"].get(key) or {}).get("world_y")

    def near(key, want):
        return y(key) is not None and abs(y(key) - want) <= TOL

    s2 = rec["steps"].get("R2-reload") or {}
    l2, l4 = rec["logs"].get("R2-reload") or [], rec["logs"].get("R4-reverted") or []
    loaded = [ln for ln in l2 if "WorldMeshOverride" in ln and "loaded" in ln and "Terrain" in ln]
    rec["verdict"] = {
        "R0": near("R0-before", tg["C"]["live_y"]),
        "R1": near("R1-control", tg["C"]["live_y"]),
        "R2": (near("R2-reload", tg["C"]["predict_y"]) and any("[ff9mapkit s170] harness world reload" in ln for ln in l2)
               and bool(loaded) and all(SOURCE in ln for ln in loaded) and s2.get("ok") is True),
        # the story is untouched: every reload ran from the same world state and ScenarioCounter (world_reload itself
        # refuses a world that comes back as another state)
        "story": len({(s.get("world"), s.get("scenario")) for k, s in rec["steps"].items()
                      if k in ("R2-reload", "R3-outside", "R4-reverted")}) == 1,
        "R3": near("R3-outside", tg["OS"]["live_y"]),
        "R4": (near("R4-reverted", tg["C"]["live_y"])
               and not any("WorldMeshOverride" in ln and "loaded" in ln for ln in l4)
               and (rec.get("revert") or {}).get("rc") == 0),
        "quit": rec.get("game_closed") is True,
    }
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(rec["verdict"])
    print(f"-> {RESULT}")


if __name__ == "__main__":
    fn = {"site": site, "build": build, "run": run}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
