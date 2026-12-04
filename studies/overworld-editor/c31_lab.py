"""Rung C31: a BLANK WORLD as an option of the World tab -- registered, built on, walked into and reloaded in place,
proven in game by the harness.

    py studies/overworld-editor/c31_lab.py build     # register 9013, the island card into its draft, the door field
    py studies/overworld-editor/c31_lab.py run       # promote, in game D1 + P1 + R1 + R0, revert, close the game

THE WORLD. ``world-blank`` registers blank world 9013 in FF9CustomMap-world (its ``WorldScene 9013 WORLD13`` line and
the WORLD11 dispatcher copies; the line is read at launch, so the lab's launch is the relaunch). Its land comes from
the World tab's cards into the folder's BLANK-WORLD draft (``FF9CustomMap-world.disc9.draft``):
  ISLAND   the island card's Accept: ``world-island ... --target-disc 9 --all-sea-target`` at block (12,10), where the
           game's own world has land of its own -- in the blank world it is open sea;
  RESHAPE  (in ``run``, after the landing) the Reshape card's Accept: ``world-terrain ... --target-disc 9``, a raise
           at the island's centre, promoted while the game stands there.

THE DOOR. A scratch field (30951, PATHDGATE's room verbatim) whose ``[[gateway]] to = "worldmap", world = 9013,
arrive = [x, z]`` is the declarative door this rung adds (the body Path D's rung 6 spliced in by hand).

THE PREDICTIONS (c31_prep.json, from the kit's own ground query over the blank world -- ``RenderSite(disc=9)`` with
the draft standing in for the live folder; tolerance TOL). In game (C27's stock route to world 9000, then one
attached session):
  D1 world_warp into the door, walk south into its gateway: the game leaves the field for WORLD 9013 and the party
     stands at the arrive point, on the island's ground (the predicted y);
  P1 teleport over the island: each point's ground is the predicted y (the blank world's land is the draft's);
  R1 the Reshape card's raise promoted, then ``tools/world_reload.py``'s reload with ``world = 9013`` (the World tab's
     Show in game on a blank world): the centre stands at the raised prediction, the rim where it was;
  R0 the same reload asked for world 9014: refused before anything is sent (the game is on 9013).
The registration is LEFT in place (the World tab offers the blank world from it; ``world-blank --remove`` takes it
back); the lab's land and its door field are taken back.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_lab as C1                                                    # noqa: E402  (the paths, the ground probe)
import c2_lab as C2                                                    # noqa: E402  (the shell steps, the promote)
import c5u_lab as U                                                    # noqa: E402  (the kit call)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE = "FF9CustomMap-world"
WORLD = 9013
DOOR = 30951
CENTRE = (800.0, -672.0)                                               # block (12,10): rung 6's arrival
ARRIVE = (800.37, -672.29)
SEEDS = (11, 5, 3, 7, 13, 17)
RAISE = {"op": "raise", "radius": 10.0, "amount": 2.0}
OUT = HERE / "out" / "c31_lab"
PREP = HERE / "out" / "c31_prep.json"
RESULT = HERE / "out" / "c31_result.json"
BENCH = REPO / "studies" / "path-d-new-world" / "rung6" / "fieldside"
TOL = 0.15

DOOR_TOML = f'''# C31DOOR ({DOOR}) -- rung C31's door into blank world {WORLD}: PATHDGATE's room, verbatim, with the
# declarative [[gateway]] world = {WORLD} in place of rung 6's hand-spliced WorldMap({WORLD}).
[field]
id = {DOOR}
name = "C31DOOR"
area = 11
text_block = {DOOR}
title = "C31DOOR -- the door into blank world {WORLD}"

[camera]
pitch = 48.0
distance = 4500
fov = 42.2
[camera.frame]
back = 205
front = 432

[walkmesh]
quad = [[-1220, 257], [1220, 257], [1220, -1931], [-1220, -1931]]
frame = "world"

[[layers]]
image = "art/back.png"
z = 4000
[[layers]]
image = "art/floor.png"
z = 3000

[player]
spawn = [0, 0]
face = 0

[[gateway]]                     # the front strip, walked out across heading -z (FRONT = toward the camera)
to = "worldmap"
world = {WORLD}
arrive = [{ARRIVE[0]}, {ARRIVE[1]}]
zone = [[-600, -1900], [600, -1900], [600, -1500], [-600, -1500]]
'''


def _ring(at, r):
    pts = {"C": at}
    for k, a in (("E", 0), ("N", 90), ("W", 180), ("S", 270)):
        pts[k] = (round(at[0] + r * math.cos(math.radians(a)), 2), round(at[1] + r * math.sin(math.radians(a)), 2))
    return pts


def _site(draft):
    from ff9mapkit.world import render as R
    names = [p.name for p in R.game_stack(GAME)]
    stack = tuple(draft if n == SOURCE else GAME / n for n in names)
    dnames = [draft.name if n == SOURCE else n for n in names]
    return R.RenderSite(cells=(), disc=9, game=GAME, stack=stack), dnames


def _predict(draft, points) -> dict:
    site, names = _site(draft)
    out = {}
    for k, (x, z) in points.items():
        g = C1._ground(site, x, z, names)
        out[k] = {"x": x, "z": z, "y": g.get("stand_y"), "part": g.get("part"), "modelled": g.get("modelled")}
    return out


def _check(argv):
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=900)
    return r.returncode, r.stdout[-1200:], r.stderr[-1200:]


def build():
    from ff9mapkit import deploystack as DS
    from ff9mapkit.world import blankworld as BW, draft as D, islandedit as IE
    if C1._game_running():
        raise SystemExit("FF9 is running: close it first (the registration is read at launch)")
    for f in DS.parse_folder_names((GAME / "Memoria.ini").read_text(encoding="utf-8", errors="ignore")):
        held = DS.dictionary_ids_at(GAME / f).get(DOOR)
        assert held is None or held[1] == "C31DOOR", f"{DOOR} is {f}'s {held}: pick another scratch id"
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S")}
    # the world: back up the folder's DictionaryPatch first (an install file), then world-blank
    patch = GAME / SOURCE / "DictionaryPatch.txt"
    bak = C1.MAIN_BACKUPS / f"c31-{time.strftime('%Y%m%d-%H%M%S')}" / SOURCE / "DictionaryPatch.txt"
    bak.parent.mkdir(parents=True, exist_ok=True)
    if patch.is_file():
        shutil.copy2(patch, bak)
    rec["backup"] = str(bak) if patch.is_file() else None
    rep = OUT / "blank.json"
    U._kit(["--game", str(GAME), "world-blank", "--report-json", str(rep)])
    rec["blank"] = json.loads(rep.read_text(encoding="utf-8"))
    st = BW.status(GAME, SOURCE)
    assert st["registered"] and st["id"] == WORLD and st["loaded"], st
    print(f"blank world: {st}")
    # the island card's Check then Accept, into the blank world's draft
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    assert draft.name == f"{SOURCE}.disc9.draft" and D.draft_discs(draft) == (9,), draft
    blank_args = ["--target-disc", "9", "--all-sea-target"]
    seed, tried = None, []
    for s in SEEDS:
        rc, out, err = _check(["--game", str(GAME)] + IE.command(str(draft), CENTRE, seed=s, dry_run=True)
                              + blank_args)
        tried.append({"seed": s, "rc": rc, "tail": (out + err)[-300:]})
        if rc == 0:
            seed = s
            break
    assert seed is not None, tried
    card = IE.command(str(draft), CENTRE, seed=seed, dry_run=False) + blank_args
    r = U._kit(["--game", str(GAME)] + card)
    edits = sorted(D.edits(draft))
    print(f"island seed {seed}: {len(edits)} files\n{r.stdout[-600:]}")
    assert edits and all("/Disc9/" in e for e in edits), edits
    pts = _ring(ARRIVE, 12.0)
    pred = _predict(draft, pts)
    for k, v in pred.items():
        print(f"  {k} at {v['x']}, {v['z']}: y {v['y']} ({v['part']})")
    assert all(v["y"] is not None and v["y"] > 0.5 for v in pred.values()), "a point is not on the island"
    # the door
    door = OUT / "door"
    (door / "art").mkdir(parents=True)
    for png in ("back.png", "floor.png"):
        shutil.copy2(BENCH / "art" / png, door / "art" / png)
    toml = door / "c31door.field.toml"
    toml.write_text(DOOR_TOML, encoding="utf-8")
    d = C2._sh([sys.executable, "tools/deploy_field.py", toml, "--id", DOOR], 600)
    assert d.returncode == 0, d.stderr[-800:]
    rec.update(draft=str(draft), seed=seed, tried=tried, card=card, edits=edits, points=pts, before=pred,
               door={"id": DOOR, "toml": str(toml), "deploy": d.stdout[-600:]}, arrive=ARRIVE, raise_=RAISE,
               tolerance=TOL)
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    from ff9mapkit.world import terrainedit as TE
    py = sys.executable
    draft = Path(prep["draft"])
    pts = {k: tuple(v) for k, v in prep["points"].items()}
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    promotes = 0
    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    promotes += 1
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c31-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            from world_reload import reload_and_teleport
            try:
                with Session(label="c31-lab", attach=True, verbose=False) as s:
                    rec["run_dir"] = str(s.run_dir)
                    # D1: the door
                    st0 = s.state
                    s.world_warp(DOOR)
                    s.wait_frames(30)
                    # SHORT bursts: the first run held "down" 30 frames at a time and a burst issued during the exit's
                    # fade carried into the world, walking the party 4.4u off its arrival (face 0: the camera south of
                    # him, so "down" walks north). 8 frames ends long before the 25-frame fade and the load
                    walked, left, field_xz = 0, False, None
                    while walked < 600 and not left:
                        s.walk("down", 8)
                        walked += 8
                        st = s.state
                        left = st.on_world or st.field_id != DOOR
                        if not left:
                            field_xz = (getattr(st, "player_x", None), getattr(st, "player_z", None))
                    st = s.wait_world(timeout=60)
                    st = s.world_settle()
                    d1 = {"from_world": st0.world_id, "walked_frames": walked, "last_field_xz": field_xz,
                          "world": st.world_id,
                          "at": [st.world_x, st.world_y, st.world_z],
                          "off": round(math.hypot(st.world_x - ARRIVE[0], st.world_z - ARRIVE[1]), 3),
                          "shot": str(s.shot("c31-D1-arrival"))}
                    rec["steps"]["D1"] = d1
                    print(f"D1: {d1}")
                    s.no_encounters()
                    # P1: the island's ground
                    p1 = {}
                    for k, (x, z) in pts.items():
                        s.teleport(x, z)
                        p1[k] = s.world_settle().world_y
                    rec["steps"]["P1"] = p1
                    print(f"P1: {p1}")
                    # R1: the Reshape card's raise, promoted, then Show in game on the blank world
                    card = TE.command(str(draft), ARRIVE, dry_run=False, **RAISE) + ["--target-disc", "9"]
                    U._kit(["--game", str(GAME)] + card)
                    rec["reshape_card"] = card
                    after = _predict(draft, pts)
                    rec["after"] = after
                    rec["promote2"] = C2._promote(prep)
                    assert rec["promote2"]["rc"] == 0, rec["promote2"]
                    promotes += 1
                    out = reload_and_teleport(s, *ARRIVE, shot="c31-R1", world=WORLD)
                    r1 = {"reload": out}
                    for k, (x, z) in pts.items():
                        s.teleport(x, z)
                        r1[k] = s.world_settle().world_y
                    rec["steps"]["R1"] = r1
                    print("R1: " + ", ".join(f"{k} {r1[k]}" for k in pts))
                    # R0: the reload asked for another world is refused before anything is sent
                    try:
                        reload_and_teleport(s, *ARRIVE, world=WORLD + 1)
                        rec["steps"]["R0"] = {"refused": None}
                    except RuntimeError as e:
                        rec["steps"]["R0"] = {"refused": str(e)}
                    print(f"R0: {rec['steps']['R0']}")
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        rec["revert"] = [C2._promote(prep, "--revert") for _ in range(promotes)]   # never leave the lab's land live
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c31-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        undo = next(p for p in (C1.MAIN_BACKUPS.parent / "tools" / "scroll_out" / f"revert_deploy_{DOOR}.py",
                                REPO / "tools" / "scroll_out" / f"revert_deploy_{DOOR}.py") if p.is_file())
        und = C2._sh([py, undo], 300)                                 # (deploy_field writes it in the MAIN repo)
        rec["door_reverted"] = und.returncode == 0
        rec["land_left"] = sorted(str(p) for p in (GAME / SOURCE / "FF9_Data/WorldMap/Disc9").rglob("*.ff9mesh"))
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    st, before, after = rec["steps"], prep["before"], rec.get("after") or {}

    def near(got, want):
        return got is not None and want is not None and abs(got - want) <= TOL
    d1, p1, r1 = st.get("D1") or {}, st.get("P1") or {}, st.get("R1") or {}
    rec["verdict"] = {
        "D1": d1.get("world") == WORLD and d1.get("off") is not None and d1["off"] <= 2.0
              and near(d1["at"][1], before["C"]["y"]),
        "P1": bool(p1) and all(near(p1.get(k), before[k]["y"]) for k in pts),
        "R1": bool(r1) and all(near(r1.get(k), after[k]["y"]) for k in pts)
              and after["C"]["y"] - before["C"]["y"] >= 1.0,
        "R0": "not the blank world" in ((st.get("R0") or {}).get("refused") or ""),
        "revert": all(r.get("rc") == 0 for r in rec["revert"]) and not rec["land_left"],
        "door": rec.get("door_reverted") is True,
        "quit": rec.get("game_closed") is True,
    }
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(rec["verdict"])
    print(f"-> {RESULT}")


if __name__ == "__main__":
    fn = {"build": build, "run": run}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
