"""Rung C24: an island of a DRAWN coast -- the World tab's island card in "Draw the coast", promoted for the owner's walk.

    py studies/overworld-editor/c24_lab.py build     # the card lays the corners + accepts; I1 hand, I2 recipe; predictions
    py studies/overworld-editor/c24_lab.py promote   # the draft into the live folder (world-promote); read back; the map
    py studies/overworld-editor/c24_lab.py revert    # take the promote back out (world-promote --revert)

THE SHAPE. A bay opening south, laid as thirteen corners round its coast: a fat west arm, a thinner east horn, the
water between them about 38u across. No rolled blob makes this (a blob is one radius about one centre); it is the
first drawn coast to reach the game.

THE SITE. Blocks (1..2, 1..2), open sea in the north-west: stock holds no land there, the live stack holds no edit,
and of the eight blocks round the window only the diagonal (0, 0) is land.

THE EDITOR'S PATH (as C5's island): the real IslandTool (workspace/worldisland.py) with its real runner against the
real install. The shape picker goes to Draw the coast, each corner is a click (``place``), the card's Check runs
`world-island --sketch ... --dry-run`, its Accept mints into a fresh draft. Then the same command typed by hand into
a second draft (I1) and the [[island]] row through world-fuse into a third (I2): every world file compared.

NO HARNESS SESSION. The labs reached the world through bench field 6603, which left the install with the 2026-11-08
world reset, and the harness has no field-to-world verb. So this rung registers what the game should show and the
owner's walk is the first look: after the promote, `promote` reads the LIVE stack back at every probe.

REGISTERED PREDICTIONS (c24_prep.json, written by `build`; tolerance 0.15), for the walk:
  D1 at W (the west arm), N (the head of the bay's arc), E (the east horn) and the two tips TW, TE the party stands on
     the island's grass at the height point_info predicts;
  D2 at B (the middle of the bay) and S (the sea south of it) there is open water: the bay is not filled in;
  D3 the coast is one closed wall with no hole: walking the rim, nothing shows through the grass at the wall's top.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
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
MID = (128.0, -128.0)                                                  # the bay's middle: the corners stand round it
SEED = 7
OUT = HERE / "out" / "c24_lab"
PREP = HERE / "out" / "c24_prep.json"
RESULT = HERE / "out" / "c24_result.json"
TOL = 0.15


def _arc(r, degs):
    return [(MID[0] + r * math.cos(math.radians(a)), MID[1] + r * math.sin(math.radians(a))) for a in degs]


# round the outside from the east horn's tip (north is +z), then back along the bay's shore
CORNERS = _arc(46.0, (305, 350, 35, 80, 125, 170, 215, 240)) + _arc(19.0, (236, 180, 90, 0, 310))
PROBES = {"W": (180, 32.0), "N": (90, 32.0), "E": (0, 32.0), "TW": (236, 33.0), "TE": (306, 33.0)}   # (degrees, radius)
WATER = {"B": MID, "S": (MID[0], MID[1] - 60.0)}


def _drive_tool(drafts: Path) -> dict:
    """The island card drawing the coast the way clicks do, against the real install (offscreen: the card needs no
    GL; its jobs are real world-island subprocesses)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldforest import QProcessRunner
    from ff9mapkit.workspace.worldisland import ISLAND, IslandTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    pal = pick_palette("dark")
    runner = QProcessRunner()
    argvs = []
    real_start = runner.start

    def start(argv, cwd, done):
        argvs.append([str(a) for a in argv])
        real_start(argv, cwd, done)
    runner.start = start
    tool = IslandTool(pal, WorldView3DPanel(pal), game_fn=lambda: GAME, source_fn=lambda: GAME / SOURCE,
                      runner=runner, drafts_root=drafts)
    tool.open_tool()

    def pump(until, sec):
        t = time.time()
        while time.time() - t < sec:
            app.processEvents()
            if until():
                return True
            time.sleep(0.02)
        return False
    assert pump(lambda: tool._ix is not None and ISLAND in tool._outlines, 300), tool.verdict_lbl.text()
    tool.shape_box.setCurrentIndex(tool.shape_box.findData("drawn"))
    assert tool.drawn() and tool.radius.isHidden(), "the card is not drawing"
    tool.seed.setValue(SEED)
    said = []
    for x, z in CORNERS:
        tool.place(x, z, 0.0)
        said.append(tool.verdict_lbl.text())
    corners = tool.sketch()
    assert len(corners) == len(CORNERS), (len(corners), len(CORNERS))
    preview = dict(tool._preview or {})
    t0 = time.time()
    assert pump(lambda: tool._current_verdict() is not None, 600), tool.verdict_lbl.text()
    t_check = time.time() - t0
    check_text = tool.verdict_lbl.text()
    assert tool.accept_btn.isEnabled(), check_text
    centre = tuple(tool.center)
    t0 = time.time()
    tool.accept_btn.click()
    assert pump(lambda: tool._job is None and tool.center is None, 900), tool.verdict_lbl.text()
    return {"argvs": argvs, "corners": corners, "centre": centre, "said_while_laying": said[:3],
            "preview": {k: preview.get(k) for k in ("ok", "why", "blocks")}, "check": check_text,
            "accepted": tool.verdict_lbl.text(), "draft": str(tool.draft()), "check_s": round(t_check, 1),
            "accept_s": round(time.time() - t0, 1)}


def build():
    from ff9mapkit.world import draft as D, islandedit as IE, recipe as RC, render as R, sketch as SK
    if OUT.exists():
        shutil.rmtree(OUT)
    drive = _drive_tool(OUT / "drafts")
    draft = Path(drive["draft"])
    corners = [tuple(p) for p in drive["corners"]]
    print(f"card: {len(corners)} corners, centre {drive['centre']}, preview {drive['preview']}\n"
          f"  check {drive['check_s']} s: {drive['check']}\n  accept {drive['accept_s']} s: {drive['accepted']}")
    # I1 the command typed by hand (from the corners, not from the card's argv); I2 the [[island]] row through world-fuse
    text = SK.fmt(corners)
    hand = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "hand")
    hand_argv = ["--game", str(GAME), "world-island", "--mod-folder", str(hand), "--sketch", text, "--seed", str(SEED)]
    U._kit(hand_argv)
    verb = IE.command("-", None, seed=float(SEED), dry_run=False, sketch=corners)
    recipe = OUT / "bay.toml"
    recipe.write_text(RC.dumps([RC.row_for(verb)]), encoding="utf-8")
    composed = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "composed")
    U._kit(["--game", str(GAME), "world-fuse", str(recipe), "--mod-folder", str(composed)])
    ed, hd, cd = U._world(draft), U._world(hand), U._world(composed)
    d1 = sorted(k for k in set(ed) | set(hd) if ed.get(k) != hd.get(k))
    d2 = sorted(k for k in set(ed) | set(cd) if ed.get(k) != cd.get(k))
    edits = D.edits(draft)
    print(f"I1 hand: {'IDENTICAL' if not d1 else 'DIFFERS ' + str(d1[:6])}; I2 recipe: "
          f"{'IDENTICAL' if not d2 else 'DIFFERS ' + str(d2[:6])}; over {len(ed)} world files; the draft edited "
          f"{len(edits)}: {edits}")
    assert not d1 and not d2 and edits
    # the predictions: the stack with the draft standing in for the live folder
    names = [p.name for p in R.game_stack(GAME)]
    live = R.RenderSite(cells=(), disc=1, game=GAME, stack=tuple(GAME / n for n in names))
    with_draft = R.RenderSite(cells=(), disc=1, game=GAME,
                              stack=tuple(draft if n == SOURCE else GAME / n for n in names))
    dnames = [draft.name if n == SOURCE else n for n in names]
    points = {k: (MID[0] + r * math.cos(math.radians(a)) + 0.37, MID[1] + r * math.sin(math.radians(a)) - 0.29)
              for k, (a, r) in PROBES.items()}
    points.update({k: (x + 0.37, z - 0.29) for k, (x, z) in WATER.items()})
    targets = []
    for key, (x, z) in points.items():
        g, w = C1._ground(with_draft, x, z, dnames), C1._ground(live, x, z, names)
        targets.append({"key": key, "x": round(x, 2), "z": round(z, 2), "land": key in PROBES,
                        "predict_y": g["stand_y"], "part": g.get("part"), "topograph": g.get("topograph"),
                        "walkable": g.get("walkable"), "live_y": w["stand_y"], "live_part": w.get("part"),
                        "block": [int(x // 64) % 24, int(-z // 64)]})
    for t in targets:
        print(f"  {t['key']} at {t['x']}, {t['z']} (block {t['block']}): with the draft y {t['predict_y']:.3f} "
              f"({t['part']} topograph {t['topograph']}, walkable {t['walkable']}); live y {t['live_y']:.3f} "
              f"({t['live_part']})")
    bad = [t["key"] for t in targets if t["land"] != (t["part"] == "Terrain" and bool(t["walkable"])
                                                    and t["predict_y"] > 1.0)]
    assert not bad, f"the draft does not put land (or water) where the shape says at {bad}"
    assert all((t["live_y"] or 0.0) <= 0.05 for t in targets), "the site is not open sea today"
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "draft": str(draft), "sketch": text, "seed": SEED, "tool": drive,
           "hand_argv": hand_argv, "edits": edits, "I1": {"identical": not d1, "files": len(ed)},
           "I2": {"identical": not d2}, "stack": names, "tolerance": TOL, "targets": targets}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _ledger_drift() -> str:
    r = subprocess.run([sys.executable, "-m", "ff9mapkit", "--game", str(GAME), "world-ledger", "--mod-folder", SOURCE,
                        "--drift"], cwd=KIT, capture_output=True, text=True, timeout=600)
    return (r.stdout + r.stderr).strip()


def promote():
    """The draft into the live folder, by the one path there is; then the LIVE stack read back at every probe."""
    from ff9mapkit.world import render as R
    if C1._game_running():
        raise SystemExit("FF9 is running: close it first (the walk starts from a fresh launch)")
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    rec["dry"] = C2._promote(prep, "--dry-run")
    assert rec["dry"]["rc"] == 0, rec["dry"]
    rec["promote"] = C2._promote(prep, "--report-json", str(OUT / "promote.json"))
    assert rec["promote"]["rc"] == 0, rec["promote"]
    names = [p.name for p in R.game_stack(GAME)]
    live = R.RenderSite(cells=(), disc=1, game=GAME, stack=tuple(GAME / n for n in names))
    back = []
    for t in prep["targets"]:
        g = C1._ground(live, t["x"], t["z"], names)
        back.append({"key": t["key"], "live_y": g["stand_y"], "part": g.get("part"),
                     "ok": abs(g["stand_y"] - t["predict_y"]) <= 1e-6 and g.get("part") == t["part"]})
    rec["read_back"] = back
    blocks = sorted({tuple(t["block"]) for t in prep["targets"] if t["land"]})
    wm = GAME / SOURCE / "FF9_Data" / "WorldMap"
    rec["disc4"] = {f"{bx},{by}": (wm / "Disc4" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh").is_file()
                    for bx, by in blocks}
    rec["same_on_disc4"] = {
        f"{bx},{by}": C1.sha(wm / "Disc1" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh")
        == C1.sha(wm / "Disc4" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh")
        for bx, by in blocks if rec["disc4"][f"{bx},{by}"]}
    rec["drift"] = _ledger_drift().splitlines()[-1]                    # (the verdict line; the listing is the ledger)
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    for b in back:
        print(f"  {b['key']}: live y {b['live_y']:.3f} ({b['part']}) {'as predicted' if b['ok'] else 'NOT as predicted'}")
    print("disc 4:", rec["disc4"], "same bytes:", rec["same_on_disc4"])
    print("ledger:", rec["drift"])
    print(f"-> {RESULT}")
    assert all(b["ok"] for b in back) and all(rec["disc4"].values()) and rec["drift"].startswith("drift: 0 of ")


def revert():
    if C1._game_running():
        raise SystemExit("FF9 is running: close it first")
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    r = C2._promote(prep, "--revert")
    print(r["out"], r["err"])
    print("ledger:", _ledger_drift().splitlines()[-3:])


if __name__ == "__main__":
    fn = {"build": build, "promote": promote, "revert": revert}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
