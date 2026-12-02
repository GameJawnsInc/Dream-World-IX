"""Rung C25: a hill raised on STOCK land -- the World tab's Reshape the ground card, promoted for the owner's walk.

    py studies/overworld-editor/c25_lab.py build     # the card stamps the raise + accepts; I1 hand, I2 recipe; predictions
    py studies/overworld-editor/c25_lab.py promote   # the draft into the live folder (world-promote); read back
    py studies/overworld-editor/c25_lab.py revert    # take the promote back out (world-promote --revert)

THE EDIT. One stamped disc: Raise, by AMOUNT, radius RADIUS, the default smooth edge, at AT (the constants below say
where and why). `world-terrain` moves the ground's own corners (RESHAPE, never OVERLAY): the hill is the stock plain
itself, still one walkable surface with its own texture.

THE SITE. The plain the Earth Shrine stands on, at the south-east of the Outer Continent: the flattest walkable
stock ground a 16u scan of the whole map found clear of kit land and of the 26 story-switched cells. The disc is
22u west of the shrine's marker, 7u clear of its nearest stone, off its event tiles (a disc nearer the stones moves
three of them: allowed, but one variable more), 14u clear of the coast to the south-west, and it lies across the
seam between blocks (17, 5) and (17, 6): a crack there is what a two-block reshape could get wrong. Sand and grass
both lie under it. At radius 14 a 4u raise keeps its steepest edge at 27.2 degrees, under the 28.6 where the ground
texture starts to stretch.

THE EDITOR'S PATH: the real TerrainTool (workspace/worldterrain.py) with its real runner against the real install.
A click (``place``, with the height of the ground clicked, as the 3D view hands it over), the handles set, the card's
own Check (`world-terrain --dry-run`), its Accept (disc 1, then disc 4's own ground) into a fresh draft. Then the two
calls typed by hand into a second draft (I1) and the [[terrain]] row through world-fuse into a third (I2): every
world file compared.

NO HARNESS SESSION OF ITS OWN (as C24: bench 6603 left with the 2026-11-08 reset). The game is the owner's, already
running on the world map. A reshape needs no relaunch: the engine reads every block override when the world LOADS,
so after the promote the owner reloads the world from the debug menu (~ -> World -> Reload overworld on a state ->
the state the game is on) and `tools/world_teleport.py` puts the party on the hill.

REGISTERED PREDICTIONS (c25_prep.json, written by `build`; tolerance 0.15), for the walk:
  D1 at C (the disc's centre) the party stands AMOUNT higher than the plain did, within the mesh's grain;
  D2 at the four half-radius points the ground is part of the way up, and walkable: the hill can be climbed from
     every side and walked over;
  D3 at the four points outside the rim the ground is where it was: the hill meets the plain with no step;
  D4 the hill is the plain's own ground: its texture is the plain's, with no seam, hole or second surface.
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
AT = (1136.0, -380.0)                                                  # the site (the docstring's THE SITE)
RADIUS, AMOUNT = 14.0, 4.0                                             # the plain is at y 2.7: a dome to about 6.7
OUT = HERE / "out" / "c25_lab"
PREP = HERE / "out" / "c25_prep.json"
RESULT = HERE / "out" / "c25_result.json"
TOL = 0.15
COMPASS = {"N": 90, "E": 0, "S": 270, "W": 180}


def _points() -> dict:
    """C, the four half-radius points, the four points 4u outside the rim (a walker's offset from the lattice)."""
    pts = {"C": (AT[0] + 0.37, AT[1] - 0.29)}
    for k, a in COMPASS.items():
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts["H" + k] = (AT[0] + 0.5 * RADIUS * c + 0.37, AT[1] + 0.5 * RADIUS * s - 0.29)
        pts["O" + k] = (AT[0] + (RADIUS + 4.0) * c + 0.37, AT[1] + (RADIUS + 4.0) * s - 0.29)
    return pts


def _sites():
    from ff9mapkit.world import render as R
    names = [p.name for p in R.game_stack(GAME)]
    return names, R.RenderSite(cells=(), disc=1, game=GAME, stack=tuple(GAME / n for n in names))


def _drive_tool(drafts: Path, y_click: float) -> dict:
    """The reshape card as clicks drive it, against the real install (offscreen: the card needs no GL; its jobs are
    real world-terrain subprocesses)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldforest import QProcessRunner
    from ff9mapkit.workspace.worldterrain import TerrainTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    pal = pick_palette("dark")
    runner = QProcessRunner()
    argvs = []
    real_start = runner.start

    def start(argv, cwd, done):
        argvs.append([str(a) for a in argv])
        real_start(argv, cwd, done)
    runner.start = start
    tool = TerrainTool(pal, WorldView3DPanel(pal), game_fn=lambda: GAME, source_fn=lambda: GAME / SOURCE,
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
    assert pump(lambda: tool._ix is not None, 300), tool.verdict_lbl.text()
    assert tool.op() == "raise"                                        # the card opens on Raise
    tool.radius.setValue(RADIUS)
    tool.amount.setValue(AMOUNT)
    tool.place(AT[0], AT[1], y_click)
    preview = dict(tool._preview or {})
    row = tool.row()
    t0 = time.time()
    assert pump(lambda: tool._current_verdict() is not None, 600), tool.verdict_lbl.text()
    t_check = time.time() - t0
    check_text, verdict = tool.verdict_lbl.text(), dict(tool._current_verdict())
    assert tool.accept_btn.isEnabled(), check_text
    t0 = time.time()
    tool.accept_btn.click()
    assert pump(lambda: tool._job is None and tool.center is None, 900), tool.verdict_lbl.text()
    return {"argvs": argvs, "row": row, "preview": {k: preview.get(k) for k in ("ok", "why", "blocks")},
            "check": check_text, "report": verdict.get("report"), "blocks": verdict.get("blocks"),
            "accepted": tool.verdict_lbl.text(), "disc4": tool._disc4, "draft": str(tool.draft()),
            "check_s": round(t_check, 1), "accept_s": round(time.time() - t0, 1)}


def build():
    from ff9mapkit.world import draft as D, recipe as RC, render as R, terrainedit as TE
    if OUT.exists():
        shutil.rmtree(OUT)
    names, live = _sites()
    y_click = C1._ground(live, AT[0], AT[1], names)["stand_y"]         # what the 3D view's pick hands the card
    drive = _drive_tool(OUT / "drafts", y_click)
    draft = Path(drive["draft"])
    print(f"card: {drive['row']}\n  check {drive['check_s']} s: {drive['check']}\n  accept {drive['accept_s']} s "
          f"(disc 4: {drive['disc4']}): {drive['accepted']}")
    assert drive["disc4"] is True, "disc 4's own call did not pass"
    # I1 the two calls typed by hand (from the numbers, not from the card's argv); I2 the [[terrain]] row through
    # world-fuse
    at = f"{AT[0]:g},{AT[1]:g}"
    hand = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "hand")
    hand_argvs = [["--game", str(GAME), "world-terrain", "--mod-folder", str(hand), "--at", at, "--radius",
                   f"{RADIUS:g}", "--raise", f"{AMOUNT:g}"],
                  ["--game", str(GAME), "world-terrain", "--mod-folder", str(hand), "--at", at, "--radius",
                   f"{RADIUS:g}", "--raise", f"{AMOUNT:g}", "--disc", "4", "--skip-mirror"]]
    for argv in hand_argvs:
        U._kit(argv)
    verb = TE.command("-", AT, op="raise", radius=RADIUS, amount=AMOUNT, dry_run=False)
    recipe = OUT / "hill.toml"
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
    assert {e.split("/")[2] for e in edits} == {"Disc1", "Disc4"}, "a reshape's draft holds both discs"
    assert all(e.endswith(" Terrain.ff9mesh") for e in edits), "a reshape writes the ground and nothing else"
    # the predictions: the stack with the draft standing in for the live folder
    with_draft = R.RenderSite(cells=(), disc=1, game=GAME,
                              stack=tuple(draft if n == SOURCE else GAME / n for n in names))
    dnames = [draft.name if n == SOURCE else n for n in names]
    targets = []
    for key, (x, z) in _points().items():
        g, w = C1._ground(with_draft, x, z, dnames), C1._ground(live, x, z, names)
        targets.append({"key": key, "x": round(x, 2), "z": round(z, 2), "predict_y": g["stand_y"],
                        "part": g.get("part"), "topograph": g.get("topograph"), "walkable": g.get("walkable"),
                        "live_y": w["stand_y"], "live_topograph": w.get("topograph"),
                        "rise": round(g["stand_y"] - w["stand_y"], 3),
                        "block": [int(x // 64) % 24, int(-z // 64)]})
    for t in targets:
        print(f"  {t['key']:>2} at {t['x']}, {t['z']} (block {t['block']}): today y {t['live_y']:.3f}, with the draft "
              f"y {t['predict_y']:.3f} (rise {t['rise']:+.3f}; {t['part']} topograph {t['topograph']}, walkable "
              f"{t['walkable']})")
    by = {t["key"]: t for t in targets}
    assert all(t["part"] == "Terrain" and t["walkable"] for t in targets), "a point is not walkable ground"
    assert all(t["topograph"] == t["live_topograph"] for t in targets), "the reshape changed a tile's kind"
    assert 0.6 * AMOUNT <= by["C"]["rise"] <= AMOUNT + 1e-6, by["C"]
    assert all(0.15 * AMOUNT <= by["H" + k]["rise"] <= 0.85 * AMOUNT for k in COMPASS), "a flank is not part way up"
    assert all(abs(by["O" + k]["rise"]) <= 1e-6 for k in COMPASS), "the ground outside the rim moved"
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "draft": str(draft), "at": list(AT), "radius": RADIUS,
           "amount": AMOUNT, "y_click": y_click, "tool": drive, "hand_argvs": hand_argvs, "edits": edits,
           "I1": {"identical": not d1, "files": len(ed)}, "I2": {"identical": not d2}, "stack": names,
           "tolerance": TOL, "targets": targets}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _ledger_drift() -> str:
    r = subprocess.run([sys.executable, "-m", "ff9mapkit", "--game", str(GAME), "world-ledger", "--mod-folder", SOURCE,
                        "--drift"], cwd=KIT, capture_output=True, text=True, timeout=600)
    return (r.stdout + r.stderr).strip()


def promote():
    """The draft into the live folder, by the one path there is; then the LIVE stack read back at every probe. The
    game may be running: it reads the world's files only when the world loads."""
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    draft = Path(prep["draft"])
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "game_running": C1._game_running()}
    rec["dry"] = C2._promote(prep, "--dry-run")
    assert rec["dry"]["rc"] == 0, rec["dry"]
    rec["promote"] = C2._promote(prep, "--report-json", str(OUT / "promote.json"))
    assert rec["promote"]["rc"] == 0, rec["promote"]
    names, live = _sites()
    back = []
    for t in prep["targets"]:
        g = C1._ground(live, t["x"], t["z"], names)
        back.append({"key": t["key"], "live_y": g["stand_y"], "part": g.get("part"),
                     "ok": abs(g["stand_y"] - t["predict_y"]) <= 1e-6 and g.get("part") == t["part"]})
    rec["read_back"] = back
    # the live files against the draft's, both discs (disc 4 is its own ground's reshape, not a copy of disc 1's)
    rec["same_as_draft"] = {e: (GAME / SOURCE / e).is_file() and C1.sha(GAME / SOURCE / e) == C1.sha(draft / e)
                            for e in prep["edits"]}
    rec["drift"] = _ledger_drift().splitlines()[-1]                    # (the verdict line; the listing is the ledger)
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    for b in back:
        print(f"  {b['key']:>2}: live y {b['live_y']:.3f} ({b['part']}) {'as predicted' if b['ok'] else 'NOT as predicted'}")
    print("live files the draft's bytes:", sum(rec["same_as_draft"].values()), "of", len(rec["same_as_draft"]))
    print("ledger:", rec["drift"])
    print(f"-> {RESULT}")
    assert all(b["ok"] for b in back) and all(rec["same_as_draft"].values()) and \
        rec["drift"].startswith("drift: 0 of ")


def revert():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    r = C2._promote(prep, "--revert")
    print(r["out"], r["err"])
    print("ledger:", _ledger_drift().splitlines()[-1])


if __name__ == "__main__":
    fn = {"build": build, "promote": promote, "revert": revert}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
