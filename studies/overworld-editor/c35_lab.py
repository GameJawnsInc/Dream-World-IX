"""Rung C35: a LARGE drawn island -- the drawn-coast cap raised from 400u to 900u, proven in game by the harness on blank
world 9013: a C about 880u across (the owner drew a ~600u one and was refused), walked into through the door, every part
of it ground at the height the kit predicts.

    py studies/overworld-editor/c35_lab.py build     # the C into the blank world's draft (the card's command), the door
    py studies/overworld-editor/c35_lab.py run       # promote, in game D1 + the probes, take it back, close

THE ISLAND. A drawn C (``world-island --sketch``, the island card's own command with its ``--target-disc 9
--all-sea-target``): 14 corners round a 300-degree arc, outer radius 471u (x) by 377u (z), inner half that, its bay
opening east. Its SOUTH arm holds C31's door arrival (800.37, -672.29) mid-band, about 93u from either coast, so the
door lands the party on it; the C runs north to z -12, x 329 to 1209: about 880u across, 122 blocks. (The first
placement, the arrival on a west-opening C's east body, reached block (3, 9) -- the Water Shrine's, which the engine
loads in its own order and the kit refuses on any disc: every seed was refused by the mint, after its full run. The
card's preview now says so at once.) The first seed whose dry run passes is accepted. Probes: the arrival, then eight points spread over the land (farthest-point
sampling on a 16u grid, each at least 10u from the coast), predicted over ``RenderSite(disc=9)`` with the draft in the
folder's place.

  D1  world_warp 30951, walk south into its gateway -> world 9013, on the C; the seconds from the field to a settled
      world are recorded (the island is ~120 blocks of overrides)
  P*  teleport to each probe, settle: the party's y against the prediction; a capture at four of them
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
SOURCE, WORLD, DOOR, ARRIVE = C31.SOURCE, C31.WORLD, C31.DOOR, C31.ARRIVE
R_OUT = 471.0                                                          # the C about 880u across (the cap is 900u)
C_CENTRE = (ARRIVE[0], ARRIVE[1] + 0.6 * R_OUT)                        # the arrival on the C's south arm, mid-band
SEEDS = (5, 11, 3, 7, 13, 17, 19, 23)
OUT = HERE / "out" / "c35_lab"
PREP = HERE / "out" / "c35_prep.json"
RESULT = HERE / "out" / "c35_result.json"
TOL = 0.15
BLANK = ["--target-disc", "9", "--all-sea-target"]
_disc9_files = C33._disc9_files


def corners(n=14):
    """``n`` corners round a C opening east: the outer arc, then the inner one back."""
    m = n // 2
    cx, cz = C_CENTRE
    out = [(cx + R_OUT * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * R_OUT * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * R_OUT * math.cos(math.radians(330 - 300 * k / (n - m - 1))),
              cz + 0.4 * R_OUT * math.sin(math.radians(330 - 300 * k / (n - m - 1)))) for k in range(n - m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def _kit(argv, report=None, timeout=3600):
    argv = ["--game", str(GAME)] + [str(a) for a in argv]
    if report is not None:
        argv += ["--report-json", str(report)]
    t = time.time()
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=timeout)
    out = {"rc": r.returncode, "s": round(time.time() - t, 1), "out": r.stdout[-1500:], "err": r.stderr[-800:],
           "argv": argv[:6] + ["..."]}
    if report is not None and Path(report).is_file():
        out["report"] = json.loads(Path(report).read_text(encoding="utf-8"))
    return out


def probes(ring, k=8):
    """Farthest-point sampling over the land: start at the arrival, then each next point the farthest from those
    taken, on a 16u grid, every one at least 10u from the coast."""
    from ff9mapkit.world import sketch as SK
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    cand = [(x, z) for x in range(int(min(xs)) + 8, int(max(xs)), 16) for z in range(int(min(zs)) + 8, int(max(zs)), 16)
            if SK._inside(x, z, ring) and SK._coast_distance(x, z, ring) >= 10.0]
    taken = [ARRIVE]
    for _ in range(k):
        p = max(cand, key=lambda c: min(math.dist(c, t) for t in taken))
        taken.append((float(p[0]), float(p[1])))
    return {f"P{i}": p for i, p in enumerate(taken[1:], 1)}


def build():
    from ff9mapkit import deploystack as DS
    from ff9mapkit.world import blankworld as BW, draft as D, islandedit as IE, sketch as SK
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
    pts = corners()
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "corners": pts, "max_span": SK.MAX_SPAN}
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    seed, tried = None, []
    for s in SEEDS:
        ring = SK.dress(pts, seed=float(s))
        span = max(max(p[0] for p in ring) - min(p[0] for p in ring), max(p[1] for p in ring) - min(p[1] for p in ring))
        ck = SK.check(ring)
        if not ck["ok"] or not (SK._inside(*ARRIVE, ring) and SK._coast_distance(*ARRIVE, ring) >= 12.0):
            tried.append({"seed": s, "span": round(span, 1), "cheap": ck["why"] or "the arrival is not well inside"})
            continue
        chk = _kit(IE.command(str(draft), None, seed=float(s), sketch=pts, dry_run=True) + BLANK,
                   report=OUT / f"check-{s}.json")
        tried.append({"seed": s, "span": round(span, 1), "rc": chk["rc"], "s": chk["s"],
                      "refused": (chk.get("report") or {}).get("refused")})
        print(f"seed {s}: span {span:.0f}u, dry run rc {chk['rc']} in {chk['s']} s")
        if chk["rc"] == 0:
            seed = s
            break
    assert seed is not None, tried
    acc = _kit(IE.command(str(draft), None, seed=float(seed), sketch=pts, dry_run=False) + BLANK,
               report=OUT / "accept.json")
    assert acc["rc"] == 0, acc
    edits = sorted(D.edits(draft))
    assert edits and all("/Disc9/" in e for e in edits), edits
    ring = SK.dress(pts, seed=float(seed))
    spots = {"arrive": ARRIVE, **probes(ring)}
    pred = C31._predict(draft, spots)
    for k, v in pred.items():
        print(f"  {k} at {v['x']}, {v['z']}: y {v['y']} ({v['part']})")
    assert all(v["y"] is not None and v["y"] > 0.5 for v in pred.values()), "a probe is not on land"
    blocks = sorted({tuple(b) for b in (acc.get("report") or {}).get("blocks") or ()})
    door = OUT / "door"
    (door / "art").mkdir(parents=True)
    for png in ("back.png", "floor.png"):
        shutil.copy2(C31.BENCH / "art" / png, door / "art" / png)
    toml = door / "c31door.field.toml"
    toml.write_text(C31.DOOR_TOML, encoding="utf-8")
    d = C2._sh([sys.executable, "tools/deploy_field.py", toml, "--id", DOOR], 600)
    assert d.returncode == 0, d.stderr[-800:]
    rec.update(draft=str(draft), seed=seed, tried=tried, check_s=tried[-1].get("s"), accept_s=acc["s"],
               span=tried[-1]["span"], blocks=blocks, files=len(edits), points=spots, before=pred,
               door={"id": DOOR, "deploy": d.stdout[-600:]}, tolerance=TOL)
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"seed {seed}, span {rec['span']}u, {len(blocks)} blocks, {len(edits)} files; check {rec['check_s']} s, "
          f"accept {acc['s']} s -> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    pts = {k: tuple(v) for k, v in prep["points"].items()}
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    t0 = time.time()
    rec["promote"] = C2._promote(prep)
    rec["promote_s"] = round(time.time() - t0, 1)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c35-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c35-lab", attach=True, verbose=False) as s:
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
                    t1 = time.time()
                    st = s.world_settle() if s.wait_world(timeout=120) else s.state
                    rec["steps"]["D1"] = {"world": st.world_id, "at": [st.world_x, st.world_y, st.world_z],
                                          "walked_frames": walked, "load_s": round(time.time() - t1, 2),
                                          "shot": str(s.shot("c35-D1-arrival"))}
                    print(f"D1: {rec['steps']['D1']}")
                    s.no_encounters()
                    probes_ = {}
                    for i, (k, (x, z)) in enumerate(pts.items()):
                        if k == "arrive":
                            continue
                        s.teleport(x, z)
                        st = s.world_settle()
                        probes_[k] = {"y": st.world_y, "world": st.world_id, "at": [st.world_x, st.world_z]}
                        if i % 2 == 0:
                            s.wait_frames(20)
                            probes_[k]["shot"] = str(s.shot(f"c35-{k}"))
                        print(f"  {k}: {probes_[k]}")
                    rec["steps"]["P"] = probes_
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c35-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        rec["revert"] = C2._promote(prep, "--revert")
        d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
        if rec["revert"]["rc"] != 0:                                   # there was no land before the lab: park it
            park = C1.MAIN_BACKUPS / f"c35-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-left"
            for p in _disc9_files():
                dest = park / Path(p).relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(p, dest)
            rec["parked"] = str(park)
        rec["land_left"] = _disc9_files()
        if _disc9_files(parks=True):
            park = C1.MAIN_BACKUPS / f"c35-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-parks"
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
    d1, probes_ = st.get("D1") or {}, st.get("P") or {}
    rec["verdict"] = {
        "D1": d1.get("world") == WORLD and near(d1.get("at", [0, None])[1], before["arrive"]["y"]),
        **{k: (probes_.get(k) or {}).get("world") == WORLD and near((probes_.get(k) or {}).get("y"), before[k]["y"])
           for k in pts if k != "arrive"},
        "cleanup": not rec.get("land_left") and rec.get("door_reverted") and rec.get("game_closed"),
    }
    rec["diffs"] = {k: (round(probes_[k]["y"] - before[k]["y"], 3) if probes_.get(k) and before[k]["y"] is not None
                        else None) for k in pts if k != "arrive"}
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rec["verdict"], indent=1), json.dumps(rec["diffs"]), "load", d1.get("load_s"))


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
