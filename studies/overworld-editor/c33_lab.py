"""Rung C33: more cards on a blank world -- Add mountain, Add forest, Add a hill and Carry a coast write into blank world
9013 (``--target-disc 9``; the carry ``--all-sea-target`` too), proven in game by the harness: the party stands on
each feature at the height the kit predicts.

    py studies/overworld-editor/c33_lab.py build     # the island and its relief into the blank world's draft, the door
    py studies/overworld-editor/c33_lab.py run       # promote, in game D1 + one probe set per feature, take it back

THE WORLD. Blank world 9013 (registered in FF9CustomMap-world by C31, left live, no land). Into the folder's blank-world
draft, as the cards' Accepts write it (each card's own command, the card's blank arguments after it):
  ISLAND    ``world-island --center 800,-672 --radius R --seed S --target-disc 9 --all-sea-target`` (C31's site, wider:
            the first R and seed whose dry run passes)
  MOUNTAIN  ``world-mountain --donor 0,0`` (uaho) at the lawful spot nearest its anchor, then
  FOREST    ``world-forest --donor 15,15`` (forest-blob), then
  HILL      ``world-hill`` (height 4.2, radius 18) -- each spot picked as the card's own preview picks it (the island
            read from the draft's Disc9, as the C33 read does), clear of the door's arrival and of the others, and
            judged by the verb's dry run before its Accept
  CARRY     ``world-transplant --cell 16,10 --donor 7,17 --target-disc 9 --all-sea-target`` (beach-island) onto the
            blank world's open sea east of the island
then the kit's predictions over ``RenderSite(disc=9)`` with the draft in the folder's place: the arrival, the hill's
top and flank, the canopy, the massif's teleport point and its apron, the carried island's middle.

THE DOOR. C31's scratch field 30951 with ``[[gateway]] world = 9013``.

  D1  world_warp 30951, walk south into its gateway -> world 9013 on the island
  P*  teleport to each predicted point, settle: the party's y against the prediction; a capture at each feature
Then the promote reverted (no land before the lab), the writes' own .bak parks moved to the main repo's backups, the
door field reverted, the game closed.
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

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE, WORLD, DOOR, CENTRE, ARRIVE = C31.SOURCE, C31.WORLD, C31.DOOR, C31.CENTRE, C31.ARRIVE
RADII = (72.0, 64.0, 56.0)
MASSIF, CANOPY, CARRY_CELL, CARRY_DONOR = "0,0", (15, 15), (16, 10), (7, 17)
HILL = {"height": 4.2, "radius": 18.0}
# east of the arrival for the massif: world-mountain probes plain ground at (x - rim - 4, z), and run 1's anchor west of
# the centre put every lawful spot on the island's west edge, where that probe is sea (refused, as on the game's world)
ANCHORS = {"mountain": (CENTRE[0] + 32.0, CENTRE[1] - 22.0), "forest": (CENTRE[0] - 30.0, CENTRE[1] - 20.0),
           "hill": (CENTRE[0] - 4.0, CENTRE[1] + 34.0)}
OUT = HERE / "out" / "c33_lab"
PREP = HERE / "out" / "c33_prep.json"
RESULT = HERE / "out" / "c33_result.json"
TOL = 0.15
B9 = ["--target-disc", "9"]


def _disc9_files(*, parks: bool = False) -> list:
    d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
    return sorted(str(p) for p in d9.rglob("*") if p.is_file() and (".bak-" in p.name) == parks) \
        if d9.is_dir() else []


def _kit(argv, report=None):
    argv = ["--game", str(GAME)] + [str(a) for a in argv]
    if report is not None:
        argv += ["--report-json", str(report)]
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=1800)
    out = {"rc": r.returncode, "out": r.stdout[-1200:], "err": r.stderr[-800:], "argv": argv}
    if report is not None and Path(report).is_file():
        out["report"] = json.loads(Path(report).read_text(encoding="utf-8"))
    return out


def _soup(draft):
    from ff9mapkit.world import forestedit as FE, interior as IN
    from ff9mapkit.workspace.worldforest import WHOLE_MAP
    return FE.SoupIndex(IN.soup_from_blocks(IN.read_deployed_blocks(str(draft), near=WHOLE_MAP[0],
                                                                    reach=WHOLE_MAP[1], game=GAME, target_disc=9)))


def _candidates(anchor, keep_clear, r):
    """Every 4u spot within 72u of the island's centre, nearest the anchor first, ``r + 8``u clear of each
    ``(point, radius)`` in ``keep_clear`` (the arrival, the features placed)."""
    pts = [(CENTRE[0] + dx, CENTRE[1] + dz) for dx in range(-72, 73, 4) for dz in range(-72, 73, 4)]
    pts = [p for p in pts if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= r + qr + 8.0 for q, qr in keep_clear)]
    return sorted(pts, key=lambda p: math.hypot(p[0] - anchor[0], p[1] - anchor[1]))


def _place(name, draft, keep_clear, rec):
    """The card's flow for one feature: its preview over the draft's island, the verb's dry run, then its Accept."""
    from ff9mapkit.world import forestedit as FE, hilledit as HE, mountainedit as ME
    ix = _soup(draft)
    if name == "mountain":
        ol = ME.outline(MASSIF, game=GAME)
        r = ol.r_rim

        def lawful(p):
            _t, rim = ME.placed(ol, p, ground_y=3.2)
            return ME.footprint_preview(ix, p, rim[:, [0, 2]], ol.r_rim)["ok"]                 and ix.ground_y(p[0] - ol.r_rim - 5.0, p[1]) is not None       # (the verb's outside-rim probe)

        def cmd(p, dry):
            return ME.command(draft, p, MASSIF, reach=ME.reach_for(ol.r_rim), dry_run=dry) + B9
    elif name == "forest":
        ol = FE.outline(CANOPY, game=GAME)
        r = float(max(math.hypot(x, z) for x, _y, z in ol.rim))

        def lawful(p):
            _t, rim = FE.placed(ol, p, ground_y=3.2)
            return FE.footprint_preview(ix, rim[:, [0, 2]])["ok"]

        def cmd(p, dry):
            return FE.command(draft, p, CANOPY, dry_run=dry) + B9
    else:
        r = HILL["radius"]

        def lawful(p):
            return HE.preview(ix, p, HILL["height"], HILL["radius"])["ok"]

        def cmd(p, dry):
            return HE.command(draft, p, dry_run=dry, **HILL) + B9
    tried = []
    for p in _candidates(ANCHORS[name], keep_clear, r):
        if not lawful(p):
            continue
        chk = _kit(cmd(p, True), report=OUT / f"{name}-check.json")
        tried.append({"at": p, "rc": chk["rc"], "tail": (chk["out"] + chk["err"])[-300:]})
        if chk["rc"] == 0 and (chk.get("report") or {}).get("ok"):
            acc = _kit(cmd(p, False), report=OUT / f"{name}-accept.json")
            assert acc["rc"] == 0, acc
            rec[name] = {"at": p, "r": r, "check": chk.get("report"), "accept": acc.get("report"), "argv": acc["argv"],
                         "tried": tried}
            print(f"{name} at {p} (r {r:.1f}): {acc['out'][-300:]}")
            return p, r
        if len(tried) >= 6:
            break
    raise SystemExit(f"no lawful spot passed for the {name}: {tried}")


def build():
    from ff9mapkit import deploystack as DS
    from ff9mapkit.world import blankworld as BW, draft as D, islandedit as IE
    from ff9mapkit.world import landmark as LM
    from ff9mapkit.world import transplantedit as TE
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
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "blank": st}
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    # the island card's Check then Accept
    island, tried = None, []
    for radius in RADII:
        for s in C31.SEEDS:
            chk = _kit(IE.command(str(draft), CENTRE, seed=s, radius=radius, dry_run=True) + B9 + ["--all-sea-target"])
            tried.append({"radius": radius, "seed": s, "rc": chk["rc"]})
            if chk["rc"] == 0:
                island = (radius, s)
                break
        if island:
            break
    assert island is not None, tried
    acc = _kit(IE.command(str(draft), CENTRE, seed=island[1], radius=island[0], dry_run=False) + B9
               + ["--all-sea-target"])
    assert acc["rc"] == 0, acc
    rec["island"] = {"radius": island[0], "seed": island[1], "tried": tried, "argv": acc["argv"]}
    print(f"island r {island[0]} seed {island[1]}")
    # the relief, each where its card's preview passes, clear of the arrival and of the others
    keep = [(ARRIVE, 4.0)]
    for name in ("mountain", "forest", "hill"):
        keep.append(_place(name, draft, keep, rec))
    # the coast carried onto the blank world's open sea
    chk = _kit(TE.command(draft, CARRY_CELL, CARRY_DONOR, dry_run=True) + B9 + ["--all-sea-target"],
               report=OUT / "carry-check.json")
    assert chk["rc"] == 0 and chk["report"]["ok"], chk
    acc = _kit(TE.command(draft, CARRY_CELL, CARRY_DONOR, dry_run=False) + B9 + ["--all-sea-target"],
               report=OUT / "carry-accept.json")
    assert acc["rc"] == 0, acc
    sh = (chk["report"].get("shift") or [0.0, 0.0])
    rec["carry"] = {"cell": CARRY_CELL, "donor": CARRY_DONOR, "shift": sh, "accept": acc.get("report"),
                    "argv": acc["argv"]}
    edits = sorted(D.edits(draft))
    assert edits and all("/Disc9/" in e for e in edits), edits
    # the probe points and their predictions
    m, f, h = rec["mountain"], rec["forest"], rec["hill"]
    tp = ((m.get("accept") or {}).get("report") or {}).get("teleport") or [m["at"][0] - m["r"] - 6.0, m["at"][1]]
    pts = {"arrive": ARRIVE,
           "hill_top": tuple(h["at"]), "hill_flank": (h["at"][0] + HILL["radius"] * 0.5, h["at"][1]),
           "forest": tuple(f["at"]), "forest_edge": (f["at"][0], f["at"][1] + f["r"] * 0.6),
           "mountain_tp": (round(tp[0], 2), round(tp[1], 2)),
           "mountain_apron": (m["at"][0], m["at"][1] + m["r"] + 4.0),
           "carry": (64.0 * CARRY_CELL[0] + 32.0, -(64.0 * CARRY_CELL[1] + 32.0))}   # (shift auto centres it)
    pred = C31._predict(draft, pts)
    for k, v in pred.items():
        print(f"  {k} at {v['x']}, {v['z']}: y {v['y']} ({v['part']})")
    # the door (C31's field, as C31 deployed it)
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
    missing = [k for k, v in pred.items() if v["y"] is None]
    print(f"-> {PREP}" + (f"  (no prediction at {missing})" if missing else ""))


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    pts = {k: tuple(v) for k, v in prep["points"].items()}
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c33-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c33-lab", attach=True, verbose=False) as s:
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
                                          "walked_frames": walked, "shot": str(s.shot("c33-D1-arrival"))}
                    print(f"D1: {rec['steps']['D1']}")
                    s.no_encounters()
                    probes = {}
                    for k, (x, z) in pts.items():
                        if k == "arrive":
                            continue
                        s.teleport(x, z)
                        st = s.world_settle()
                        probes[k] = {"y": st.world_y, "world": st.world_id, "at": [st.world_x, st.world_z]}
                        if k in ("hill_top", "forest", "mountain_tp", "carry"):
                            s.wait_frames(20)
                            probes[k]["shot"] = str(s.shot(f"c33-{k}"))
                        print(f"  {k}: {probes[k]}")
                    rec["steps"]["P"] = probes
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c33-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        rec["revert"] = C2._promote(prep, "--revert")
        if rec["revert"]["rc"] != 0:                                   # there was no land before the lab: park it
            park = C1.MAIN_BACKUPS / f"c33-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-left"
            d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
            for p in _disc9_files():
                dest = park / Path(p).relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(p, dest)
            rec["parked"] = str(park)
        rec["land_left"] = _disc9_files()
        if _disc9_files(parks=True):                                   # the writes' own backups: to the main repo
            park = C1.MAIN_BACKUPS / f"c33-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-parks"
            d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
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
