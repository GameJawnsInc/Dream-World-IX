"""Rung C32: the WAY OUT of a blank world -- the landmark card's ``world-landmark --disc 9`` placed on the blank
world's own land, proven in game by the harness: a "!" that waits for Confirm, Confirm into a field of your own, and
the round trip back in through the C31 door.

    py studies/overworld-editor/c32_lab.py build     # the island into the blank world's draft, the door field
    py studies/overworld-editor/c32_lab.py run       # promote, in game D1 X0 X1 XC X2 L1 L2, take it all back, close

THE WORLD. Blank world 9013 (registered in FF9CustomMap-world by C31, left live). Its land is C31's: the island card's
Accept (``world-island ... --target-disc 9 --all-sea-target``) at block (12,10), in the folder's blank-world draft,
promoted at the start of ``run``.

THE DOOR. C31's scratch field 30951 (PATHDGATE's room) with the declarative ``[[gateway]] world = 9013`` door; the way
out enters the same field, so one field closes the loop.

THE WAY OUT (EXIT, cell (24,21), the cluster pulled 8u inside it): ``world-landmark --mod-folder FF9CustomMap-world
--disc 9 --at 792,-680 --enters 30951``, run WHILE THE GAME STANDS IN WORLD 9013, then the World tab's Show in game
(``reload_and_teleport(world=9013)``): whether a blank world's way out is picked up by the in-place reload, or needs
the world entered again, is the one thing measured here that the kit cannot predict.
  D1  the door: world_warp 30951, walk south into its gateway -> world 9013 on the island (C31's step)
  X0  the way out placed (its report), the reload onto its trigger
  X1  standing on it 90 frames: still in world 9013 (no warp without Confirm); the capture shows the "!"
  XC  the control: 20u east, off its tiles, Confirm: still in world 9013
  X2  back on its tiles, Confirm: field 30951, with control (if the reload did not pick it up, the world is entered
      again through the door and X2 is asked once more -- the record says which)
  L1  field 30951's gateway again: world 9013 (the loop)
  L2  the way out again, Confirm: field 30951
Then the way out is removed (the blank world's script back to its template, byte for byte), the promote reverted (or,
if the exit's tiles keep the revert from proving its bytes, the lab's Disc9 land parked in the main repo's backups:
there was none before), the door field reverted, the game closed.
"""
from __future__ import annotations

import hashlib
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
import c31_lab as C31                                                  # noqa: E402  (the island, the door, the probes)
import c5u_lab as U                                                    # noqa: E402  (the kit call)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE, WORLD, DOOR, CENTRE, ARRIVE = C31.SOURCE, C31.WORLD, C31.DOOR, C31.CENTRE, C31.ARRIVE
EXIT = (792.0, -680.0)                                                 # cell (24,21): 11.4u from the door's arrival
CONTROL = (ARRIVE[0] + 20.0, ARRIVE[1])                                # on the island, off the way out's tiles
OUT = HERE / "out" / "c32_lab"
PREP = HERE / "out" / "c32_prep.json"
RESULT = HERE / "out" / "c32_result.json"
TOL = 0.15
EB = ("StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/world/{lang}/"
      "EVT_WORLD_WORLD13.eb.bytes")
LANGS = ("us", "uk", "jp", "es", "fr", "gr", "it")


def _scripts() -> dict:
    return {lang: hashlib.sha256((GAME / SOURCE / EB.format(lang=lang)).read_bytes()).hexdigest() for lang in LANGS}


def _disc9_files(*, parks: bool = False) -> list:
    """The blank world's land files in the folder (``parks``: the ``.bak-<ts>`` backups its writes left beside them
    instead -- run 2 counted those as land, and the cleanup verdict read false on a clean install)."""
    d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"
    return sorted(str(p) for p in d9.rglob("*") if p.is_file() and (".bak-" in p.name) == parks)         if d9.is_dir() else []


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
    assert st["registered"] and st["id"] == WORLD and st["loaded"] and len(st["scripts"]) == 7, st
    assert not _disc9_files(), f"the blank world already has land: {_disc9_files()[:3]} (the lab parks only its own)"
    assert LM.deployed(SOURCE, game=GAME, disc=9) == [], "the blank world already has a way out"
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "blank": st, "scripts_before": _scripts()}
    # the island card's Check then Accept, into the blank world's draft (C31's island)
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts", disc=9)
    blank_args = ["--target-disc", "9", "--all-sea-target"]
    seed, tried = None, []
    for s in C31.SEEDS:
        rc, out, err = C31._check(["--game", str(GAME)] + IE.command(str(draft), CENTRE, seed=s, dry_run=True)
                                  + blank_args)
        tried.append({"seed": s, "rc": rc, "tail": (out + err)[-300:]})
        if rc == 0:
            seed = s
            break
    assert seed is not None, tried
    card = IE.command(str(draft), CENTRE, seed=seed, dry_run=False) + blank_args
    U._kit(["--game", str(GAME)] + card)
    edits = sorted(D.edits(draft))
    assert edits and all("/Disc9/" in e for e in edits), edits
    pts = {"arrive": ARRIVE, "exit": EXIT, "control": CONTROL, **{f"exit_{k}": v for k, v in
                                                                 C31._ring(EXIT, 5.0).items() if k != "C"}}
    pred = C31._predict(draft, pts)
    for k, v in pred.items():
        print(f"  {k} at {v['x']}, {v['z']}: y {v['y']} ({v['part']})")
    assert all(v["y"] is not None and v["y"] > 0.5 for v in pred.values()), "a point is not on the island"
    trig = LM.trigger_for(EXIT)
    assert LM.cell_for(EXIT) != LM.cell_for(ARRIVE) and math.hypot(ARRIVE[0] - trig[0][0], ARRIVE[1] - trig[0][1]) \
        > trig[1] + 3.0, trig
    # the door (C31's field, as C31 deployed it)
    door = OUT / "door"
    (door / "art").mkdir(parents=True)
    for png in ("back.png", "floor.png"):
        shutil.copy2(C31.BENCH / "art" / png, door / "art" / png)
    toml = door / "c31door.field.toml"
    toml.write_text(C31.DOOR_TOML, encoding="utf-8")
    d = C2._sh([sys.executable, "tools/deploy_field.py", toml, "--id", DOOR], 600)
    assert d.returncode == 0, d.stderr[-800:]
    rec.update(draft=str(draft), seed=seed, tried=tried, card=card, edits=edits, points=pts, before=pred,
               trigger={"centre": trig[0], "radius": trig[1]}, door={"id": DOOR, "deploy": d.stdout[-600:]},
               tolerance=TOL)
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _landmark(*extra, report=None):
    argv = ["--game", str(GAME), "world-landmark", "--mod-folder", SOURCE, "--disc", "9", *extra]
    if report is not None:
        argv += ["--report-json", str(report)]
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=600)
    out = {"rc": r.returncode, "out": r.stdout[-1500:], "err": r.stderr[-800:]}
    if report is not None and Path(report).is_file():
        out["report"] = json.loads(Path(report).read_text(encoding="utf-8"))
    return out


def _in_world(st) -> bool:
    return st.ui_state == "WorldHUD" and st.world_id == WORLD


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}
    tpl = prep["scripts_before"]
    placed = False
    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c32-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            from world_reload import reload_and_teleport
            try:
                with Session(label="c32-lab", attach=True, verbose=False) as s:
                    rec["run_dir"] = str(s.run_dir)

                    def door(key):
                        """world_warp into the door field from any world, walk south into its gateway (8-frame
                        bursts: C31's law), and return the world it lands in."""
                        if s.state.ui_state == "WorldHUD":
                            s.world_warp(DOOR)
                        s.wait_playable(timeout=60)
                        s.wait_frames(30)
                        walked, left = 0, False
                        while walked < 600 and not left:
                            s.walk("down", 8)
                            walked += 8
                            st = s.state
                            left = st.ui_state != "FieldHUD" or st.field_id != DOOR
                        st = s.world_settle() if s.wait_world(timeout=60) else s.state
                        return {"world": st.world_id, "at": [st.world_x, st.world_y, st.world_z],
                                "walked_frames": walked, "shot": str(s.shot(f"c32-{key}"))}

                    def confirm_out(key):
                        """Press Confirm where the party stands; ``{"field", "at", ...}`` once a field hands control
                        back, or ``{"stayed": world}`` when nothing happened in 6 s."""
                        s.press("confirm", 2)
                        t0 = time.time()
                        while time.time() - t0 < 6.0:
                            st = s.state
                            if st.ui_state != "WorldHUD" or st.fading:
                                break
                            s.wait_frames(10)
                        st = s.state
                        if _in_world(st) and not st.fading:
                            return {"stayed": st.world_id}
                        st = s.wait_playable(timeout=60)
                        return {"field": st.field_id, "seconds": round(time.time() - t0, 2),
                                "at": [getattr(st, "player_x", None), getattr(st, "player_z", None)],
                                "shot": str(s.shot(f"c32-{key}"))}

                    # D1: in through the door
                    d1 = door("D1-arrival")
                    rec["steps"]["D1"] = d1
                    print(f"D1: {d1}")
                    s.no_encounters()
                    # X0: the way out, placed while the game stands in the blank world, then Show in game
                    x0 = _landmark("--at", f"{EXIT[0]:g},{EXIT[1]:g}", "--enters", str(DOOR),
                                   report=OUT / "exit.json")
                    placed = x0["rc"] == 0
                    x0["scripts_after"] = _scripts()
                    x0["reload"] = reload_and_teleport(s, *EXIT, shot="c32-X0", world=WORLD)
                    rec["steps"]["X0"] = x0
                    print(f"X0: rc {x0['rc']}, {x0['out'][-400:]}")
                    assert placed, x0
                    # X1: standing on it -- no warp without Confirm
                    s.wait_frames(90)
                    st = s.state
                    rec["steps"]["X1"] = {"in_world": _in_world(st), "at": [st.world_x, st.world_y, st.world_z],
                                          "shot": str(s.shot("c32-X1-bang"))}
                    print(f"X1: {rec['steps']['X1']}")
                    # XC: off its tiles, Confirm does nothing
                    s.teleport(*CONTROL)
                    s.world_settle()
                    rec["steps"]["XC"] = confirm_out("XC")
                    print(f"XC: {rec['steps']['XC']}")
                    # X2: on its tiles, Confirm -> the field
                    s.teleport(*EXIT)
                    s.world_settle()
                    s.wait_frames(20)
                    x2 = confirm_out("X2-field")
                    rec["steps"]["X2"] = x2
                    print(f"X2: {x2}")
                    if x2.get("stayed") is not None:            # the reload did not pick the script up: enter again
                        rec["hot_reload"] = False
                        rec["steps"]["X2re"] = {"door": door("X2re-arrival")}
                        s.teleport(*EXIT)
                        s.world_settle()
                        s.wait_frames(20)
                        rec["steps"]["X2re"]["out"] = confirm_out("X2re-field")
                        print(f"X2re: {rec['steps']['X2re']}")
                    else:
                        rec["hot_reload"] = True
                    # L1 + L2: the loop, once more
                    l1 = door("L1-arrival")
                    rec["steps"]["L1"] = l1
                    print(f"L1: {l1}")
                    s.teleport(*EXIT)
                    s.world_settle()
                    s.wait_frames(20)
                    rec["steps"]["L2"] = confirm_out("L2-field")
                    print(f"L2: {rec['steps']['L2']}")
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c32-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        if placed:                                                     # the way out back out: the template again
            rec["remove"] = _landmark("--remove", "--at", f"{EXIT[0]:g},{EXIT[1]:g}", report=OUT / "remove.json")
        rec["scripts_restored"] = _scripts() == tpl
        rec["revert"] = C2._promote(prep, "--revert")
        if rec["revert"]["rc"] != 0:                                   # the exit's tiles changed the promoted block:
            park = C1.MAIN_BACKUPS / f"c32-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-left"   # there was no land
            d9 = GAME / SOURCE / "FF9_Data" / "WorldMap" / "Disc9"                            # before the lab
            for p in sorted(q for q in d9.rglob("*") if q.is_file()):
                dest = park / p.relative_to(d9)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), dest)
            rec["parked"] = str(park)
        rec["land_left"] = _disc9_files()
        if _disc9_files(parks=True):                                   # the writes' own backups: to the main repo
            park = C1.MAIN_BACKUPS / f"c32-{time.strftime('%Y%m%d-%H%M%S')}" / "Disc9-parks"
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
    x2 = (st.get("X2re") or {}).get("out") if st.get("X2re") else st.get("X2")

    def near(got, want):
        return got is not None and want is not None and abs(got - want) <= TOL
    rec["verdict"] = {
        "D1": (st.get("D1") or {}).get("world") == WORLD and near((st.get("D1") or {}).get("at", [0, None])[1],
                                                                   before["arrive"]["y"]),
        "X0": (st.get("X0") or {}).get("rc") == 0 and (st.get("X0") or {}).get("report", {}).get("world") == WORLD,
        "X1": bool((st.get("X1") or {}).get("in_world")),
        "XC": (st.get("XC") or {}).get("stayed") == WORLD,
        "X2": (x2 or {}).get("field") == DOOR,
        "L1": (st.get("L1") or {}).get("world") == WORLD,
        "L2": (st.get("L2") or {}).get("field") == DOOR,
        "cleanup": rec.get("scripts_restored") and not rec.get("land_left") and rec.get("door_reverted")
                   and rec.get("game_closed"),
    }
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rec["verdict"], indent=1), "hot_reload:", rec.get("hot_reload"))


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
