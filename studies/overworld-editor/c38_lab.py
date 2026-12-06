"""Rung C38: a minted island's coast SHAPED, proven in game by the harness on blank world 9013: a rolled island with
its east coast pushed out and its west coast pulled in (the card's own command, ``world-island --coast-edit``), walked
into through C31's door, and stood on where the new headland is and where the new bay's shore is.

    py studies/overworld-editor/c38_lab.py build     # the island and its two edits into the blank world's draft, the door
    py studies/overworld-editor/c38_lab.py run       # promote, in game D1 + the probes, take it back, close

THE ISLAND. A rolled island of radius 56 centred on C31's door arrival (800.37, -672.29), so the door lands the party
in its middle; the first seed whose shaped dry run passes. Its EAST-most coast point is pushed out 10u over a 60u
stretch, its WEST-most pulled in 8u over 48u (``islandedit.command(..., coast_edits=)``, with the blank world's
``--target-disc 9 --all-sea-target``). Predicted over ``RenderSite(disc=9)`` with the draft in the folder's place:

  HEAD    on the headland, 4u inland of the moved coast: land now, SEA before the edit (asserted offline)
  BAYIN   just inside the bay's new shore, 5u inland of the moved coast
  BAYGONE between the old and the new west coast: land before, SEA now (asserted offline only: never teleported to)
  FAR     the north coast, 10u inland: the same ground before and after (a control)

  D1  world_warp 30951, walk south into its gateway -> world 9013, on the island
  P*  teleport to HEAD, BAYIN and FAR, settle: the party's y against the prediction; a capture at each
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
import c35_lab as C35                                                  # noqa: E402  (its kit runner)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE, WORLD, DOOR, ARRIVE = C31.SOURCE, C31.WORLD, C31.DOOR, C31.ARRIVE
RADIUS = 56.0
PUSH = (60.0, 10.0)                                                    # (width, depth): the east coast out
PULL = (48.0, -8.0)                                                    # the west coast in
SEEDS = (5, 11, 3, 7, 13, 17, 19, 23, 29, 31)
OUT = HERE / "out" / "c38_lab"
PREP = HERE / "out" / "c38_prep.json"
RESULT = HERE / "out" / "c38_result.json"
TOL = 0.15
BLANK = ["--target-disc", "9", "--all-sea-target"]
_disc9_files = C33._disc9_files
_kit = C35._kit


def _inland(p, c, d):
    """``d`` u from ``p`` toward ``c``."""
    vx, vz = c[0] - p[0], c[1] - p[1]
    n = math.hypot(vx, vz)
    return (p[0] + d * vx / n, p[1] + d * vz / n)


def _plan(seed):
    """The two edits and the probes for ``seed``, or the reason this seed is no use."""
    from ff9mapkit.world import islandedit as IE, sketch as SK
    ring0 = [tuple(map(float, p)) for p in IE.outline(ARRIVE, radius=RADIUS, seed=float(seed))]
    e = max(ring0, key=lambda p: p[0])
    w = min(ring0, key=lambda p: p[0])
    n = min(ring0, key=lambda p: p[1])                                 # (z grows south: the smallest z is north)
    edits = [(e[0], e[1], *PUSH), (w[0], w[1], *PULL)]
    laws = IE.coast_laws(ARRIVE, radius=RADIUS, seed=float(seed), coast_edits=edits)
    if not laws.get("ok"):
        return None, laws.get("why")
    ring1 = [tuple(map(float, p)) for p in IE.outline(ARRIVE, radius=RADIUS, seed=float(seed), coast_edits=edits)]
    e1 = min(ring1, key=lambda p: math.dist(p, (e[0] + PUSH[1], e[1])))   # the headland's tip, near where it went
    w1 = min(ring1, key=lambda p: math.dist(p, (w[0] - PULL[1], w[1])))   # the bay's new shore (PULL is negative)
    spots = {"HEAD": _inland(e1, ARRIVE, 4.0), "BAYIN": _inland(w1, ARRIVE, 5.0),
             "BAYGONE": ((w[0] + w1[0]) / 2, (w[1] + w1[1]) / 2), "FAR": _inland(n, ARRIVE, 10.0)}
    inside0 = {k: SK._inside(*p, ring0) for k, p in spots.items()}
    inside1 = {k: SK._inside(*p, ring1) for k, p in spots.items()}
    want = {"HEAD": (False, True), "BAYIN": (True, True), "BAYGONE": (True, False), "FAR": (True, True)}
    bad = [k for k in spots if (inside0[k], inside1[k]) != want[k]]
    if bad:
        return None, f"probes not where they must be: {bad}"
    return {"edits": edits, "spots": spots, "moved": {"east": [e, e1], "west": [w, w1]}}, None


def build():
    from ff9mapkit import deploystack as DS
    from ff9mapkit.world import blankworld as BW, draft as D, islandedit as IE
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
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "radius": RADIUS, "push": PUSH, "pull": PULL}
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    seed, plan, tried = None, None, []
    for s in SEEDS:
        plan, why = _plan(s)
        if plan is None:
            tried.append({"seed": s, "cheap": why})
            continue
        chk = _kit(IE.command(str(draft), ARRIVE, seed=float(s), radius=RADIUS, coast_edits=plan["edits"],
                              dry_run=True) + BLANK, report=OUT / f"check-{s}.json")
        tried.append({"seed": s, "rc": chk["rc"], "s": chk["s"], "refused": (chk.get("report") or {}).get("refused")})
        print(f"seed {s}: shaped dry run rc {chk['rc']} in {chk['s']} s")
        if chk["rc"] == 0:
            seed = s
            break
    assert seed is not None, tried
    # the unedited island first, in a twin draft, so the probes' "before" is measured, not assumed
    twin = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "twin", disc=9)
    acc0 = _kit(IE.command(str(twin), ARRIVE, seed=float(seed), radius=RADIUS, dry_run=False) + BLANK,
                report=OUT / "accept-unedited.json")
    assert acc0["rc"] == 0, acc0
    acc = _kit(IE.command(str(draft), ARRIVE, seed=float(seed), radius=RADIUS, coast_edits=plan["edits"],
                          dry_run=False) + BLANK, report=OUT / "accept.json")
    assert acc["rc"] == 0, acc
    edits = sorted(D.edits(draft))
    assert edits and all("/Disc9/" in e for e in edits), edits
    spots = {"arrive": ARRIVE, **plan["spots"]}
    before = C31._predict(twin, spots)
    pred = C31._predict(draft, spots)
    for k in spots:
        print(f"  {k} at {pred[k]['x']:.2f}, {pred[k]['z']:.2f}: y {pred[k]['y']} ({pred[k]['part']}); "
              f"unedited y {before[k]['y']} ({before[k]['part']})")
    land = lambda v: v["y"] is not None and v["y"] > 0.5                # noqa: E731
    assert land(pred["arrive"]) and land(pred["HEAD"]) and land(pred["BAYIN"]) and land(pred["FAR"]), pred
    assert not land(before["HEAD"]), ("the headland probe was land before the edit", before["HEAD"])
    assert land(before["BAYGONE"]) and not land(pred["BAYGONE"]), ("the bay did not open", before["BAYGONE"],
                                                                     pred["BAYGONE"])
    assert abs(pred["FAR"]["y"] - before["FAR"]["y"]) < 1e-6, ("the far control moved", before["FAR"], pred["FAR"])
    changed = sorted(set(edits) ^ set(D.edits(twin)))
    blocks = sorted({tuple(b) for b in (acc.get("report") or {}).get("blocks") or ()})
    door = OUT / "door"
    (door / "art").mkdir(parents=True)
    for png in ("back.png", "floor.png"):
        shutil.copy2(C31.BENCH / "art" / png, door / "art" / png)
    toml = door / "c31door.field.toml"
    toml.write_text(C31.DOOR_TOML, encoding="utf-8")
    d = C2._sh([sys.executable, "tools/deploy_field.py", toml, "--id", DOOR], 600)
    assert d.returncode == 0, d.stderr[-800:]
    rec.update(draft=str(draft), seed=seed, tried=tried, edits=plan["edits"], moved=plan["moved"],
               check_s=tried[-1].get("s"), accept_s=acc["s"], unedited_accept_s=acc0["s"], blocks=blocks,
               files=len(edits), files_only_one_side=changed, points=spots, before_edit=before, before=pred,
               coast_edit=(acc.get("report") or {}).get("coast_edit"), door={"id": DOOR, "deploy": d.stdout[-600:]},
               tolerance=TOL)
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"seed {seed}, {len(blocks)} blocks, {len(edits)} files; shaped check {rec['check_s']} s, accept "
          f"{acc['s']} s (unedited {acc0['s']} s) -> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    pts = {k: tuple(v) for k, v in prep["points"].items()}
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    t0 = time.time()
    rec["promote"] = C2._promote(prep)
    rec["promote_s"] = round(time.time() - t0, 1)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    visit = ("HEAD", "BAYIN", "FAR")                                    # never BAYGONE: it is sea now
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c38-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c38-lab", attach=True, verbose=False) as s:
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
                    st = s.world_settle() if s.wait_world(timeout=120) else s.state
                    rec["steps"]["D1"] = {"world": st.world_id, "at": [st.world_x, st.world_y, st.world_z],
                                          "walked_frames": walked, "shot": str(s.shot("c38-D1-arrival"))}
                    print(f"D1: {rec['steps']['D1']}")
                    s.no_encounters()
                    probes_ = {}
                    for k in visit:
                        x, z = pts[k]
                        s.teleport(x, z)
                        st = s.world_settle()
                        s.wait_frames(20)
                        probes_[k] = {"y": st.world_y, "world": st.world_id, "at": [st.world_x, st.world_z],
                                      "shot": str(s.shot(f"c38-{k}"))}
                        print(f"  {k}: {probes_[k]}")
                    rec["steps"]["P"] = probes_
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c38-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        rec["revert"] = C2._promote(prep, "--revert")
        d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
        if rec["revert"]["rc"] != 0:                                   # there was no land before the lab: park it
            park = C1.MAIN_BACKUPS / f"c38-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-left"
            for p in _disc9_files():
                dest = park / Path(p).relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(p, dest)
            rec["parked"] = str(park)
        rec["land_left"] = _disc9_files()
        if _disc9_files(parks=True):
            park = C1.MAIN_BACKUPS / f"c38-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-parks"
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
           for k in visit},
        "cleanup": not rec.get("land_left") and rec.get("door_reverted") and rec.get("game_closed"),
    }
    rec["diffs"] = {k: (round(probes_[k]["y"] - before[k]["y"], 3) if probes_.get(k) and before[k]["y"] is not None
                        else None) for k in visit}
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rec["verdict"], indent=1), json.dumps(rec["diffs"]))


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
