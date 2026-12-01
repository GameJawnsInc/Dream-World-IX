"""Rung C26: an enterable landmark with a building -- the World tab's Add a landmark card, placed for the owner's walk.

    py studies/overworld-editor/c26_lab.py rehearse  # the command typed by hand into a COPY of the folder; read it back
    py studies/overworld-editor/c26_lab.py place     # the card: Check, Place it (the LIVE folder); card = hand; read back
    py studies/overworld-editor/c26_lab.py remove    # take the entrance back out (the beacon stays as scenery)

THE PLACE. "Waystation": a lantern beacon (the Southern Ring's quay marker, our own geometry) on the drawn island of
rung C24, at world 106, -106 on its north-west shoulder, entering field 30980 -- a copy of the kit's island
waystation (c26/waystation.field.toml) whose exit lands back on the island, 24u from the beacon. The example's own
field 6500 exits at (228, -1187), land the 2026-11-08 world reset removed.

A LANDMARK IS NOT A DRAFT (world/landmarkedit.py): it is world scripts in every language, a line of the name table
and the ground's trigger tiles, written into the folder itself. So this lab cannot compare three drafts as the others
do. Instead:
  rehearse  copies FF9CustomMap-world out of the install and types the command into the copy. Everything the verb
            writes is listed, the landmark is read back out of the copy's own dispatchers, and the copy's ground is
            read at the trigger, the beacon and the arrival point -- before a byte of the live folder moves.
  place     backs up the live files the rehearsal showed would change (the main repo's backups/), then drives the
            real LandmarkTool with its real runner: a click, the field, the name, the building, the card's own
            Check, and Place it with its confirmation answered yes. Then every file the card wrote is compared with
            the rehearsal's (the copy cannot mirror: disc 4 is checked against disc 1 in the live folder instead).

NO HARNESS SESSION OF ITS OWN (as C24, C25). A landmark needs a RELAUNCH: the game reads world scripts and names at
launch. After it, tools/world_teleport.py puts the party at the arrival point.

REGISTERED PREDICTIONS (c26_prep.json, written by `rehearse`), for the walk:
  D1 the beacon stands on the island's north-west shoulder, seated on the grass, and the party cannot walk through it;
  D2 on the ground round it the nameplate comes up ("?" on the first approach, "Waystation" after a visit) with the
     Enter prompt, and Confirm enters the waystation (a save moogle in a harbour room);
  D3 walking back out of the room's door lands the party on the island's west arm at 96.4, -128.3, facing the beacon,
     outside the trigger tiles: no re-entry until the party walks back to it.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_lab as C1                                                    # noqa: E402  (the paths, the ground probe)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE = "FF9CustomMap-world"
AT = (106.0, -106.0)
ENTERS = 30980
NAME = "Waystation"
OBJ = REPO / "studies" / "overworld-topography" / "southern-ring" / "quay_beacon.obj"
ARRIVE = (96.4, -128.3)                                                # the field's exit (c26/waystation.field.toml)
OUT = HERE / "out" / "c26_lab"
COPY = OUT / "rehearsal" / SOURCE
PREP = HERE / "out" / "c26_prep.json"
RESULT = HERE / "out" / "c26_result.json"


def _files(root: Path) -> dict:
    """Every file of a mod folder but its ledger, lock files and parked backups: relative path -> sha256."""
    out = {}
    for p in root.rglob("*"):
        if not p.is_file() or ".bak-" in p.name or p.name.endswith(".lock") or p.name.startswith(".ff9world"):
            continue
        out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _kit(argv, check=True):
    r = subprocess.run([sys.executable, "-m", "ff9mapkit", "--game", str(GAME)] + [str(a) for a in argv], cwd=KIT,
                       capture_output=True, text=True, timeout=900)
    if check and r.returncode != 0:
        raise SystemExit(f"{' '.join(str(a) for a in argv)}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r


def _ground(folder, names_live):
    """Ground reads with ``folder`` standing in for the live folder: the trigger disc's middle and four points 6u out,
    the beacon's own spot, the arrival point, and a point well clear of everything."""
    from ff9mapkit.world import landmark as LM, render as R
    stack = tuple(Path(folder) if n == SOURCE else GAME / n for n in names_live)
    names = [Path(folder).name if n == SOURCE else n for n in names_live]
    site = R.RenderSite(cells=(), disc=1, game=GAME, stack=stack)
    (tx, tz), radius, _moved = LM.trigger_for(AT)
    pts = {"B": AT, "A": ARRIVE, "FAR": (AT[0] - 8.0, AT[1] - 18.0)}
    for k, (dx, dz) in {"TN": (0, 6), "TE": (6, 0), "TS": (0, -6), "TW": (-6, 0)}.items():
        pts[k] = (tx + dx, tz + dz)
    out = []
    for key, (x, z) in pts.items():
        g = C1._ground(site, x + 0.37, z - 0.29, names)
        out.append({"key": key, "x": round(x + 0.37, 2), "z": round(z - 0.29, 2), "y": g["stand_y"],
                    "part": g.get("part"), "topograph": g.get("topograph"), "walkable": g.get("walkable"),
                    "event": g.get("event"), "idall": g.get("idall")})
    return out, {"centre": [tx, tz], "radius": radius}


def _hand_argv(folder) -> list:
    return ["world-landmark", "--mod-folder", str(folder), "--at", f"{AT[0]:g},{AT[1]:g}", "--enters", str(ENTERS),
            "--name", NAME, "--building", str(OBJ)]


def rehearse():
    from ff9mapkit.world import landmark as LM, render as R
    if OUT.exists():
        shutil.rmtree(OUT)
    COPY.parent.mkdir(parents=True)
    shutil.copytree(GAME / SOURCE, COPY, ignore=shutil.ignore_patterns("*.bak-*"))
    before = _files(COPY)
    reg = LM.registered_fields(GAME)
    assert ENTERS in reg, f"field {ENTERS} is not registered: deploy c26/waystation.field.toml first"
    dry = OUT / "dry.json"
    r = _kit(_hand_argv(COPY) + ["--dry-run", "--report-json", dry])
    plan = json.loads(dry.read_text(encoding="utf-8"))
    print("the plan (dry run):")
    for w in plan.get("words") or []:
        print("   ", w)
    assert _files(COPY) == before, "the dry run wrote something"
    rep = OUT / "hand.json"
    r = _kit(_hand_argv(COPY) + ["--report-json", rep])
    verdict = json.loads(rep.read_text(encoding="utf-8"))
    after = _files(COPY)
    new = sorted(k for k in after if k not in before)
    changed = sorted(k for k in after if k in before and after[k] != before[k])
    gone = sorted(k for k in before if k not in after)
    print(f"the hand-typed command wrote {len(new)} new file(s), changed {len(changed)}, removed {len(gone)}")
    kinds = {}
    for k in new + changed:
        kind = ("world script" if "eventbinary/world" in k.lower() else "name table" if k.lower().endswith(".mes")
                else "ground / building" if "WorldMap" in k else "other")
        kinds.setdefault(kind, []).append(k)
    for kind, ks in sorted(kinds.items()):
        print(f"   {kind}: {len(ks)}   e.g. {ks[0]}")
    rows = LM.deployed(str(COPY), game=GAME)
    print("read back out of the copy's dispatchers:", rows)
    assert len(rows) == 1 and rows[0]["name"] == NAME and rows[0]["enters"] == ENTERS, rows
    names_live = [p.name for p in R.game_stack(GAME)]
    ground, trig = _ground(COPY, names_live)
    live_ground, _t = _ground(GAME / SOURCE, names_live)
    by, was = {g["key"]: g for g in ground}, {g["key"]: g for g in live_ground}
    for g in ground:
        w = was[g["key"]]
        print(f"   {g['key']:>3} at {g['x']}, {g['z']}: y {g['y']:.3f} {g['part']} topograph {g['topograph']} walkable "
              f"{g['walkable']} event {g['event']}   (today: topograph {w['topograph']} walkable {w['walkable']} "
              f"event {w['event']})")
    assert not by["B"]["walkable"], "the beacon's footprint is not blocked"
    assert all(by[k]["walkable"] and by[k]["event"] for k in ("TN", "TE", "TS", "TW")), "a trigger point carries no event"
    assert by["A"]["walkable"] and not by["A"]["event"], "the arrival point is on a trigger tile, or not walkable"
    assert by["FAR"]["walkable"] and not by["FAR"]["event"] and by["FAR"] == was["FAR"], "ground far from it changed"
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "at": list(AT), "enters": ENTERS, "name": NAME, "obj": str(OBJ),
           "arrive": list(ARRIVE), "registered_by": reg[ENTERS], "plan_words": plan.get("words"),
           "plan_warnings": plan.get("warnings"), "verdict": {k: verdict.get(k) for k in
                                                              ("ok", "name", "enters", "case", "route", "tiles", "cell")},
           "hand_argv": _hand_argv(SOURCE), "new": new, "changed": changed, "gone": gone,
           "files": {k: after[k] for k in new + changed}, "deployed": rows, "trigger": trig, "ground": ground,
           "ground_today": live_ground, "stdout_tail": r.stdout[-1500:]}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _drive_tool() -> dict:
    """The landmark card as clicks drive it, against the real install. Its Place writes the LIVE folder."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldforest import QProcessRunner
    from ff9mapkit.workspace.worldlandmark import LandmarkTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    pal = pick_palette("dark")
    runner = QProcessRunner()
    argvs, asked = [], []
    real_start = runner.start

    def start(argv, cwd, done):
        argvs.append([str(a) for a in argv])
        real_start(argv, cwd, done)
    runner.start = start

    def ask(title, text):
        asked.append([title, text])
        return True
    tool = LandmarkTool(pal, WorldView3DPanel(pal), game_fn=lambda: GAME, source_fn=lambda: GAME / SOURCE,
                        runner=runner, drafts_root=OUT / "drafts", ask=ask, pick_file=lambda: str(OBJ))
    tool.open_tool()

    def pump(until, sec):
        t = time.time()
        while time.time() - t < sec:
            app.processEvents()
            if until():
                return True
            time.sleep(0.02)
        return False
    assert pump(lambda: tool._ix is not None and tool.enters_box.count() > 0, 300), tool.verdict_lbl.text()
    ix = tool.enters_box.findData(ENTERS)
    assert ix >= 0, f"the card's field list does not offer {ENTERS}"
    offered = tool.enters_box.itemText(ix)
    tool.enters_box.setCurrentIndex(ix)
    tool.name_edit.setText(NAME)
    tool.building_btn.click()                                          # (the file dialog's seam hands over the OBJ)
    assert tool._building == str(OBJ)
    tool.place(AT[0], AT[1], 3.2)
    t0 = time.time()
    assert pump(lambda: tool._current_verdict() is not None, 600), tool.verdict_lbl.text()
    t_check = time.time() - t0
    check_text, plan_tip = tool.verdict_lbl.text(), tool.verdict_lbl.toolTip()
    assert tool.accept_btn.isEnabled() and tool.accept_btn.text() == "Place it", check_text
    t0 = time.time()
    tool.accept_btn.click()
    assert pump(lambda: tool._job is None and tool.center is None, 900), tool.verdict_lbl.text()
    placed = tool.verdict_lbl.text()
    pump(lambda: tool.DONOR_READY if hasattr(tool, "DONOR_READY") else bool(tool._facts().get("placed")), 120)
    tool.place(AT[0], AT[1], 3.2)                                      # the same cell again: the card offers Remove
    pump(lambda: False, 0.5)
    again = {"says": tool.verdict_lbl.text(), "remove_offered": not tool.remove_btn.isHidden(),
             "place_enabled": tool.accept_btn.isEnabled()}
    return {"argvs": argvs, "asked": asked, "offered": offered, "check": check_text, "plan": plan_tip, "placed": placed,
            "again": again, "check_s": round(t_check, 1), "place_s": round(time.time() - t0, 1)}


def _ledger_drift() -> str:
    r = subprocess.run([sys.executable, "-m", "ff9mapkit", "--game", str(GAME), "world-ledger", "--mod-folder", SOURCE,
                        "--drift"], cwd=KIT, capture_output=True, text=True, timeout=600)
    return (r.stdout + r.stderr).strip()


def place():
    from ff9mapkit.world import landmark as LM, render as R
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    live = GAME / SOURCE
    # the files the rehearsal showed would change, kept in the MAIN repo's backups before the live folder moves
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = C1.MAIN_BACKUPS / f"c26-landmark-{stamp}"
    kept = []
    for rel in prep["changed"] + [k.replace("/Disc1/", "/Disc4/") for k in prep["changed"] if "/Disc1/" in k]:
        if (live / rel).is_file():
            (bak / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live / rel, bak / rel)
            kept.append(rel)
    print(f"backed up {len(kept)} live file(s) -> {bak}")
    before = _files(live)
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "game_running": C1._game_running(),
           "backup": str(bak), "backed_up": kept}
    drive = _drive_tool()
    rec["tool"] = drive
    print(f"card: offered \"{drive['offered']}\"\n  check {drive['check_s']} s: {drive['check']}\n  asked: "
          f"{drive['asked'][0][0] if drive['asked'] else None}\n  place {drive['place_s']} s: {drive['placed']}\n  "
          f"the same cell again: {drive['again']}")
    after = _files(live)
    new = sorted(k for k in after if k not in before)
    changed = sorted(k for k in after if k in before and after[k] != before[k])
    # card = hand: every file the rehearsal wrote, the same bytes in the live folder
    differ = sorted(k for k, sha in prep["files"].items() if after.get(k) != sha)
    extra = sorted(k for k in new + changed if k not in prep["files"] and "/Disc4/" not in k)
    d4 = {k: after.get(k) == after.get(k.replace("/Disc4/", "/Disc1/")) for k in new + changed if "/Disc4/" in k}
    rec.update(new=new, changed=changed, differ_from_rehearsal=differ, beyond_rehearsal=extra, disc4_same_as_disc1=d4)
    print(f"the card wrote {len(new)} new file(s), changed {len(changed)}; against the rehearsal's {len(prep['files'])}: "
          f"{'IDENTICAL' if not differ else 'DIFFERS ' + str(differ[:5])}; beyond it (disc 1): {extra}; disc 4 "
          f"mirrored: {sum(d4.values())} of {len(d4)} the same bytes as disc 1")
    rows = LM.deployed(SOURCE, game=GAME)
    rec["deployed"] = rows
    print("read back out of the live dispatchers:", rows)
    names_live = [p.name for p in R.game_stack(GAME)]
    ground, _trig = _ground(live, names_live)
    want = {g["key"]: g for g in prep["ground"]}
    rec["ground"] = ground
    rec["ground_as_rehearsed"] = all(g == want[g["key"]] for g in ground)
    lst = _kit(["world-landmark", "--mod-folder", SOURCE, "--list"], check=False)
    rec["list"] = lst.stdout.strip().splitlines()[-6:]
    print("world-landmark --list:", *rec["list"], sep="\n   ")
    rec["drift"] = _ledger_drift().splitlines()[-1]
    print("ledger:", rec["drift"])
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {RESULT}")
    assert not differ and not extra and d4 and all(d4.values()), "the card's files are not the rehearsal's"
    assert len(rows) == 1 and rows[0]["name"] == NAME and rows[0]["enters"] == ENTERS
    assert rec["ground_as_rehearsed"] and rec["drift"].startswith("drift: 0 of ")
    assert drive["again"]["remove_offered"] and not drive["again"]["place_enabled"]


def remove():
    r = _kit(["world-landmark", "--mod-folder", SOURCE, "--remove", "--at", f"{AT[0]:g},{AT[1]:g}", "--keep-building"],
             check=False)
    print(r.stdout[-2500:], r.stderr[-1500:])
    print("ledger:", _ledger_drift().splitlines()[-1])


if __name__ == "__main__":
    fn = {"rehearse": rehearse, "place": place, "remove": remove}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
