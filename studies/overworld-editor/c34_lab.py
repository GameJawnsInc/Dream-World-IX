"""Rung C34: PREFABS on a blank world -- the Add a prefab card's ``world-prefab --target-disc 9`` places a catalog
landmass into blank world 9013, held to its catalog fingerprint, proven in game by the harness: the party walks in
through the door onto one prefab and stands on both at the heights the kit predicts.

    py studies/overworld-editor/c34_lab.py build     # two prefabs into the blank world's draft, the door field
    py studies/overworld-editor/c34_lab.py run       # promote, in game D1 + the probes, take it back, close

THE WORLD. Blank world 9013 (registered in FF9CustomMap-world by C31, no land). Into the folder's blank-world draft,
as the card's Check then Accept write it (``prefabedit.command`` + the card's ``--target-disc 9``):
  A  meadow-grove-isle (an island, a forest and a hill), turn 0, anchor (12,10): its island's centre is C31's door
     arrival, so the door lands the party on the prefab
  B  crystal-reef (a walked carry unit), TURNED 90, anchor (17,9): the turned walked land on the open sea
then the kit's predictions over ``RenderSite(disc=9)`` with the draft in the folder's place: the arrival, the hill's
and the forest's centres (the catalog's rows), and for each prefab the highest, the lowest and the most central
LEVEL land point of a sample over its footprint (6x6, the reef 20x20) (level: within 0.25u one unit round it, so a teleport's rounding
cannot change the height it lands on).

  D1  world_warp 30951, walk south into its gateway -> world 9013, on prefab A
  P*  teleport to each probe, settle: the party's y against the prediction; a capture per prefab
Then the promote reverted (no land before the lab), the writes' .bak parks to the main repo's backups, the door field
reverted, the game closed.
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
import c31_lab as C31                                                  # noqa: E402  (the door, the predictions)
import c33_lab as C33                                                  # noqa: E402  (its cleanup helpers)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE, WORLD, DOOR, CENTRE, ARRIVE = C31.SOURCE, C31.WORLD, C31.DOOR, C31.CENTRE, C31.ARRIVE
PREFABS = (("A", "meadow-grove-isle", (12, 10), 0), ("B", "crystal-reef", (17, 9), 90))
OUT = HERE / "out" / "c34_lab"
PREP = HERE / "out" / "c34_prep.json"
RESULT = HERE / "out" / "c34_result.json"
TOL = 0.15
B9 = ["--target-disc", "9"]
_disc9_files = C33._disc9_files


def _kit(argv, report=None):
    argv = ["--game", str(GAME)] + [str(a) for a in argv]
    if report is not None:
        argv += ["--report-json", str(report)]
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=1800)
    out = {"rc": r.returncode, "out": r.stdout[-1500:], "err": r.stderr[-800:], "argv": argv}
    if report is not None and Path(report).is_file():
        out["report"] = json.loads(Path(report).read_text(encoding="utf-8"))
    return out


def _level_points(draft, prefab, cell, key, n=6):
    """The highest, the lowest and the most central LEVEL land points of an ``n`` x ``n`` sample over the
    footprint (the reef's shards are small: build run 1's 6x6 found two land points on it, neither level)."""
    from ff9mapkit.world import prefab as PF
    foot = PF.footprint_labels(prefab, cell)
    x0, x1 = 64.0 * min(b[0] for b in foot), 64.0 * (max(b[0] for b in foot) + 1)
    z1, z0 = -64.0 * min(b[1] for b in foot), -64.0 * (max(b[1] for b in foot) + 1)
    pts = {f"{key}_{i}_{j}": (round(x0 + (i + 0.5) * (x1 - x0) / n, 2), round(z0 + (j + 0.5) * (z1 - z0) / n, 2))
           for i in range(n) for j in range(n)}
    pred = C31._predict(draft, pts)
    land = {k: v for k, v in pred.items() if v["y"] is not None and v["y"] > 0.5 and v["part"] == "Terrain"}
    level = {}
    for k, v in land.items():
        ring = C31._predict(draft, {d: (v["x"] + dx, v["z"] + dz) for d, (dx, dz) in
                                    {"e": (1, 0), "w": (-1, 0), "n": (0, 1), "s": (0, -1)}.items()})
        ys = [r["y"] for r in ring.values()]
        if all(y is not None and abs(y - v["y"]) <= 0.25 for y in ys):
            level[k] = v
    assert level, f"prefab {key}: no level land point in its footprint sample ({len(land)} land points)"
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    hi = max(level, key=lambda k: level[k]["y"])
    lo = min(level, key=lambda k: level[k]["y"])
    mid = min(level, key=lambda k: math.hypot(level[k]["x"] - cx, level[k]["z"] - cz))
    return {f"{key}_high": (level[hi]["x"], level[hi]["z"]), f"{key}_low": (level[lo]["x"], level[lo]["z"]),
            f"{key}_mid": (level[mid]["x"], level[mid]["z"])}


def build():
    from ff9mapkit import deploystack as DS
    from ff9mapkit.world import blankworld as BW, draft as D, prefab as PF, prefabedit as PE
    from ff9mapkit.world import landmark as LM
    if C1._game_running():
        raise SystemExit("FF9 is running: close it first (the door field's registration is read at launch)")
    for f in DS.parse_folder_names((GAME / "Memoria.ini").read_text(encoding="utf-8", errors="ignore")):
        held = DS.dictionary_ids_at(GAME / f).get(DOOR)
        assert held is None or held[1] == "C31DOOR", f"{DOOR} is {f}'s {held}: pick another scratch id"
    st = BW.status(GAME, SOURCE)
    assert st["registered"] and st["id"] == WORLD and st["loaded"], st
    assert not _disc9_files(), f"the blank world already has land: {_disc9_files()[:3]} (the lab parks only its own)"
    assert LM.deployed(SOURCE, game=GAME, disc=9) == [], "the blank world has a way out: not this lab's"
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "blank": st, "prefabs": {}}
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    for key, name, cell, turn in PREFABS:
        chk = _kit(PE.command(draft, name, cell, dry_run=True, turn=turn) + B9, report=OUT / f"{key}-check.json")
        assert chk["rc"] == 0 and (chk.get("report") or {}).get("ok"), chk
        acc = _kit(PE.command(draft, name, cell, dry_run=False, turn=turn) + B9, report=OUT / f"{key}-accept.json")
        assert acc["rc"] == 0 and (acc.get("report") or {}).get("ok"), acc
        r = acc["report"]
        assert r["written_fingerprint"] == r["staged"] and r["disc"] == 9, r
        rec["prefabs"][key] = {"name": name, "cell": cell, "turn": turn, "identity": r["identity"],
                               "staged": r["staged"], "catalog": PF.get(name)["fingerprint"],
                               "blocks": r["blocks"], "argv": acc["argv"]}
        print(f"{key} {name} turn {turn} on {cell}: {r['identity']} ({len(r['blocks'])} blocks)")
    edits = sorted(D.edits(draft))
    assert edits and all("/Disc9/" in e for e in edits), edits
    a = PF.get("meadow-grove-isle")
    ox, oz = 64.0 * 12, -64.0 * 11                          # anchor (12,10)'s frame origin
    hill = next(r for r in a["rows"] if r["table"] == "hill")["center"]
    forest = next(r for r in a["rows"] if r["table"] == "forest")["center"]
    pts = {"arrive": ARRIVE, "A_hill": (ox + hill[0], oz + hill[1]), "A_forest": (ox + forest[0], oz + forest[1])}
    for key, name, cell, turn in PREFABS:
        pts.update(_level_points(draft, PF.turned(PF.get(name), turn), cell, key, n=6 if key == "A" else 20))
    pred = C31._predict(draft, pts)
    for k, v in pred.items():
        print(f"  {k} at {v['x']}, {v['z']}: y {v['y']} ({v['part']})")
    assert all(v["y"] is not None and v["y"] > 0.5 for v in pred.values()), "a probe is not on land"
    door = OUT / "door"
    (door / "art").mkdir(parents=True)
    for png in ("back.png", "floor.png"):
        shutil.copy2(C31.BENCH / "art" / png, door / "art" / png)
    toml = door / "c31door.field.toml"
    toml.write_text(C31.DOOR_TOML, encoding="utf-8")
    d = C2._sh([sys.executable, "tools/deploy_field.py", toml, "--id", DOOR], 600)
    assert d.returncode == 0, d.stderr[-800:]
    rec.update(draft=str(draft), edits=edits, points=pts, before=pred, door={"id": DOOR, "deploy": d.stdout[-600:]},
               tolerance=TOL)
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    pts = {k: tuple(v) for k, v in prep["points"].items()}
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c34-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c34-lab", attach=True, verbose=False) as s:
                    rec["run_dir"] = str(s.run_dir)
                    s.world_warp(DOOR)
                    s.wait_playable(timeout=60)
                    s.wait_frames(30)
                    walked, left = 0, False
                    while walked < 600 and not left:
                        s.walk("down", 8)                      # 8-frame bursts: C31's law
                        walked += 8
                        st = s.state
                        left = st.ui_state != "FieldHUD" or st.field_id != DOOR
                    st = s.world_settle() if s.wait_world(timeout=60) else s.state
                    rec["steps"]["D1"] = {"world": st.world_id, "at": [st.world_x, st.world_y, st.world_z],
                                          "walked_frames": walked, "shot": str(s.shot("c34-D1-arrival"))}
                    print(f"D1: {rec['steps']['D1']}")
                    s.no_encounters()
                    probes = {}
                    for k, (x, z) in pts.items():
                        if k == "arrive":
                            continue
                        s.teleport(x, z)
                        st = s.world_settle()
                        probes[k] = {"y": st.world_y, "world": st.world_id, "at": [st.world_x, st.world_z]}
                        if k in ("A_hill", "A_mid", "B_high", "B_mid"):
                            s.wait_frames(20)
                            probes[k]["shot"] = str(s.shot(f"c34-{k}"))
                        print(f"  {k}: {probes[k]}")
                    rec["steps"]["P"] = probes
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c34-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        rec["revert"] = C2._promote(prep, "--revert")
        d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
        if rec["revert"]["rc"] != 0:                                   # there was no land before the lab: park it
            park = C1.MAIN_BACKUPS / f"c34-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-left"
            for p in _disc9_files():
                dest = park / Path(p).relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(p, dest)
            rec["parked"] = str(park)
        rec["land_left"] = _disc9_files()
        if _disc9_files(parks=True):                                   # the writes' own backups: to the main repo
            park = C1.MAIN_BACKUPS / f"c34-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-parks"
            for f in _disc9_files(parks=True):
                dest = park / Path(f).relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(f, dest)
            rec["parks"] = str(park)
        undo = next(p for p in (C1.MAIN_BACKUPS.parent / "tools" / "scroll_out" / f"revert_deploy_{DOOR}.py",
                                REPO / "tools" / "scroll_out" / f"revert_deploy_{DOOR}.py") if p.is_file())
        und = C2._sh([py, undo], 300)
        rec["door_reverted"] = und.returncode == 0
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    st, before = rec["steps"], prep["before"]

    def near(got, want):
        return got is not None and want is not None and abs(got - want) <= TOL
    d1, probes = st.get("D1") or {}, st.get("P") or {}
    rec["verdict"] = {
        "D1": d1.get("world") == WORLD and near(d1.get("at", [0, None])[1], before["arrive"]["y"]),
        **{k: (probes.get(k) or {}).get("world") == WORLD and near((probes.get(k) or {}).get("y"), before[k]["y"])
           for k in pts if k != "arrive"},
        "cleanup": not rec.get("land_left") and rec.get("door_reverted") and rec.get("game_closed"),
    }
    rec["diffs"] = {k: (round(probes[k]["y"] - before[k]["y"], 3) if probes.get(k) and before[k]["y"] is not None
                        else None) for k in pts if k != "arrive"}
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rec["verdict"], indent=1), json.dumps(rec["diffs"]))


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
