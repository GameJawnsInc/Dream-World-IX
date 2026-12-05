"""Rung C38, the card side, END TO END through the real World tab: the coast card shapes a minted island's coast.

For each world -- disc 1 (a draft of the live -world folder) and disc 9 (its blank world's draft) -- and each kind of
island -- a rolled one with a mountain on it, a drawn one with a forest on it -- the REAL cards in a real ``WorldDoc``
(offscreen Qt; every job a real ``python -m ff9mapkit`` subprocess, run synchronously; the 3D scene's whole-map load
stubbed, nothing else):

  1. Add an island: the island card's click (or corners), Check, Accept.
  2. Add mountain / Add forest on it: the card's click on the island, Check, Accept.
  3. Shape a coast: a click on the island's coast clear of the relief, PUSH OUT (+), Check, Accept -- the recipe bar
     lifts the island step and the relief after it, the coast card writes the island with its edit in the step's
     place, the relief goes back on top (replayed or composed again by world-fuse).
  4. The card is back: another stretch, PULL IN (-), Check, Accept (the island row's list grows to two).
  5. Undo, Undo, Redo, Redo (the bar's buttons).
  6. THE STACKED PHASE (review of the card): a BIG PUSH (+10 over 60u, or the nearest the laws take), a stretch
     clicked ON its headland (more than 8u along from its marker, its point off the coast without the big push),
     then the big push picked by its marker and REMOVED -- the headland stretch keeps its ring point along the
     coast (``coastedit.carry_later``) -- then Undo and Redo. After every Accept the card's own line must say the
     write landed.

After every step the draft's world files are digested, with the recipe the bar would save then. THE ACCEPTANCE: every
state's bytes equal what ``world-fuse`` makes from that state's recipe, composed into a fresh draft (the bar's own
fuse argv); the undo walk ends on the fresh draft, and the redo walk on the edited one.

Nothing is written under the install: drafts and outputs live under studies/overworld-editor/out/c38card/.

    py studies/overworld-editor/perf/coast_card_e2e.py [--only disc1-rolled|disc9-drawn|...]
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
KIT = Path(os.environ.get("C38_KIT") or (WT / "ff9mapkit")).resolve()     # (--break runs on a broken copy)
if str(KIT) not in sys.path:
    sys.path.insert(0, str(KIT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SOURCE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "c38card" / ("broken-run" if os.environ.get("C38_KIT") else "")
#: THE BREAK: one token the card's own jobs read and world-fuse's rows do not (world-island's wall-run default; a
#: [[island]] row composes with the mint's own 1.0; a drawn coast refuses any other run, so the rolled case): the run
#: on this copy must find the states DIFFER
BREAK = ("ff9mapkit/cli.py", 'wis.add_argument("--rim-run", type=float, default=1.0,',
         'wis.add_argument("--rim-run", type=float, default=1.25,')
SKETCH = [(725.0, -680.0), (745.0, -735.0), (800.0, -752.0), (860.0, -735.0), (878.0, -672.0), (850.0, -610.0),
          (790.0, -595.0), (740.0, -625.0)]
CASES = {"disc1-rolled": (1, "rolled"), "disc1-drawn": (1, "drawn"), "disc9-rolled": (9, "rolled"),
         "disc9-drawn": (9, "drawn")}
PUSH, PULL = (40.0, 6.0), (48.0, -5.0)          # (width, move) of the two coast edits
#: the stacked phase (review of the card): a big push, a stretch on its headland, then the big push taken out
BIG_PUSH = ((60.0, 10.0), (60.0, 9.0), (56.0, 9.0), (48.0, 8.0))
HEADLAND = ((24.0, 3.0), (24.0, 2.0), (32.0, 2.0))


def log(*a):
    print(*a, flush=True)


def guard(p) -> Path:
    p = Path(p).resolve()
    assert not p.is_relative_to(GAME.resolve()), f"refusing to write under the install: {p}"
    return p


class SyncRunner:
    """The cards' and the bar's runner: the same argv the JobRunner starts, run to its end here, then its done."""

    def __init__(self, tag):
        self.tag, self.argvs, self.times = tag, [], []

    def start(self, argv, cwd, done):
        argv = [str(a) for a in argv]
        mf = argv[argv.index("--mod-folder") + 1] if "--mod-folder" in argv else None
        if mf is not None:
            guard(mf)
        self.argvs.append(argv)
        t0 = time.time()
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=1800,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        took = round(time.time() - t0, 1)
        verb = argv[5] if len(argv) > 5 else "?"
        self.times.append((verb, "--dry-run" in argv, took, r.returncode))
        log(f"    [{self.tag}] {verb}{' (dry run)' if '--dry-run' in argv else ''}: rc {r.returncode} in {took} s")
        done(r.returncode, r.stdout + r.stderr)

    def kill(self):
        pass

    def busy(self):
        return False

    def wait(self, msecs=0):
        return True


def world_files(root) -> dict:
    """Every world file of a draft by content: the meshes, the sidecars; not the ledger (its rows carry the time and
    the argv), the manifest a fuse writes, or backups."""
    base = Path(root) / "FF9_Data" / "WorldMap"
    out = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file() or ".bak-" in p.name or p.name.startswith(".") or p.name == "world_manifest.json":
            continue
        out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def tiny_scene():
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    sea = np.array([[0.0, 0.0, 0.0], [1536.0, 0.0, 0.0], [0.0, 0.0, -1280.0], [1536.0, 0.0, -1280.0]])
    return V.pack([("Sea4", sea, sea[:, [0, 2]] / 24.0, np.array([(0, 2, 1), (1, 2, 3)]))]), {}


def make_doc(root, disc):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import worldview3d as V
    from ff9mapkit.workspace.worlddoc import WorldDoc
    V.load_scene = lambda site, **_k: tiny_scene()
    runners = {k: SyncRunner(k) for k in ("island", "mountain", "forest", "coast", "recipe")}
    sync = {"sync": True}
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: GAME, drafts_root=guard(root),
                   island_runner=runners["island"], island_seams=dict(sync),
                   mountain_runner=runners["mountain"], mountain_seams=dict(sync),
                   forest_runner=runners["forest"], forest_seams=dict(sync),
                   coast_runner=runners["coast"], coast_seams=dict(sync),
                   recipe_runner=runners["recipe"], recipe_seams={"ask": lambda t, x: True, "sync": True})
    doc._census, doc._game = SimpleNamespace(root=SOURCE), GAME
    doc._disc = disc
    doc.set_view_mode("3d", sync=True)
    return app, doc, runners


def checked(tool):
    tool._timer.stop()
    tool._check()
    return tool._current_verdict()


def accept(tool, what):
    v = tool._current_verdict()
    assert v is not None and v["ok"], (what, tool.verdict_lbl.text())
    tool.accept_btn.click()


# ---------------------------------------------------------------- the steps, through the cards
def free_sites(it, kind, base):
    """Centres (as offsets from ``base``) whose island footprint lies on open ocean no edit holds: the island card's
    own two reads (stock land, and the draft and the stack's edits), searched on a 16u grid, nearest the map's middle
    first. A disc-1 world is crowded: the live folder holds islands of its own."""
    from ff9mapkit.world import islandedit as IE
    land = it.FE.stock_land(game=GAME) if it.disc() == 1 else set()
    every = [(bx, by) for by in range(20) for bx in range(24)]
    held = set(it._occupied(every)) | set(land)
    out = []
    for cz in range(-1216, -63, 16):
        for cx in range(96, 1441, 16):
            if kind == "drawn":
                ring = IE.outline(None, seed=7.0, sketch=[(x - 800.0 + cx, z + 672.0 + cz) for x, z in SKETCH])
            else:
                ring = IE.outline((float(cx), float(cz)), radius=56.0, seed=5.0)
            foot = {(bx % 24, by) for bx, by in IE.footprint(ring)}
            if all(0 <= by < 20 for _bx, by in foot) and not foot & held:
                out.append((cx - base[0], cz - base[1]))
    out.sort(key=lambda o: abs(o[0] + base[0] - 768.0) + abs(o[1] + base[1] + 640.0))
    return out[:24]


def add_island(doc, disc, kind):
    it = doc.open_island(sync=True)
    if kind == "drawn":
        it.shape_box.setCurrentIndex(it.shape_box.findData("drawn"))
    base = (800.0, -672.0) if disc != 1 else (768.0, -640.0)
    offsets = [(0.0, 0.0)] if disc != 1 else free_sites(it, kind, base)
    log(f"  {len(offsets)} free sites")
    for dx, dz in offsets:
        if kind == "drawn":
            it.clear_corners_btn.click()
            for x, z in SKETCH:
                it.place(x - 800.0 + base[0] + dx, z + 672.0 + base[1] + dz, 0.0)
            for s in (7, 17, 3, 11, 5):
                it.seed.setValue(s)
                if it._preview is not None and it._preview["ok"]:
                    break
        else:
            it.radius.setValue(56.0)
            it.seed.setValue(5)
            it.place(base[0] + dx, base[1] + dz, 0.0)
            tries = 0
            while it._preview is not None and not it._preview["ok"] and it._preview.get("rolled") and tries < 12:
                it.reroll_btn.click()
                tries += 1
        if it._preview is None or not it._preview["ok"]:
            continue
        v = checked(it)
        if v is not None and v["ok"]:
            log(f"  island ({kind}) at {it.center}, seed {it.seed.value()}: {it.verdict_lbl.text()[:140]}")
            row = it.row()
            accept(it, "island")
            return row
        log(f"  island refused at {it.center}: {it.verdict_lbl.text()[:200]}")
    raise SystemExit("no island placement passed")


def relief_extent(name):
    from ff9mapkit.world import forestedit as FE, mountainedit as ME
    if name == "mountain":
        return float(ME.outline("0,0", game=GAME).r_rim)
    ol = FE.outline((15, 15), game=GAME)
    return float(max(math.hypot(x, z) for x, _y, z in ol.rim))


def add_relief(doc, name, centre):
    card = doc.open_mountain(sync=True) if name == "mountain" else doc.open_forest(sync=True)
    card.donor_box.setCurrentIndex(card.donor_box.findData("0,0" if name == "mountain" else "15,15"))
    pts = [(centre[0] + dx, centre[1] + dz) for dx in range(-40, 41, 4) for dz in range(-40, 41, 4)]
    pts.sort(key=lambda p: math.hypot(p[0] - centre[0], p[1] - centre[1]))
    tried = 0
    for p in pts:
        card.place(p[0], p[1], 3.2)
        if card._preview is None or not card._preview["ok"]:
            continue
        v = checked(card)
        tried += 1
        if v is not None and v["ok"]:
            log(f"  {name} at {card.center}: {card.verdict_lbl.text()[:120]}")
            row = card.row()
            accept(card, name)
            return row
        log(f"  {name} refused at {p}: {card.verdict_lbl.text()[:160]}")
        if tried >= 5:
            break
    raise SystemExit(f"no lawful spot for the {name}")


def coast_points(row, relief_row, r_relief, width, move, avoid=()):
    """Ring indices whose whole stretch stands clear of the relief (by 12u past its reach and the move) and of the
    stretches in ``avoid``."""
    import numpy as np
    from ff9mapkit.world import coastedit as CE, sketch as SK
    ring = [tuple(p) for p in CE.ring(row)]
    fx, fz = (float(v) for v in relief_row["center"])
    nrm = SK.outward_normals(ring)
    out = []
    for i in range(0, len(ring), 2):
        try:
            span = SK.edit_span(ring, i, width + 8.0)
        except SK.CoastEditRefused:
            continue
        clear = min(math.hypot(ring[k][0] - fx, ring[k][1] - fz) for k in span) - r_relief
        if clear < 12.0 + abs(move):
            continue
        if any(math.hypot(ring[i][0] - ax, ring[i][1] - az) < (width + aw) / 2.0 + 16.0 for ax, az, aw in avoid):
            continue
        out.append((ring[i][0] + nrm[i][0] * 1.0, ring[i][1] + nrm[i][1] * 1.0))
    order = np.argsort([-math.hypot(x - fx, z - fz) for x, z in out])   # farthest from the relief first
    return [out[k] for k in order]


def shape_coast(doc, width, move, row, relief_row, r_relief, avoid=()):
    from ff9mapkit.world import coastedit as CE
    ct = doc.open_coast(sync=True) if doc._coast is None or doc._coast.isHidden() else doc._coast
    for n, (x, z) in enumerate(coast_points(row, relief_row, r_relief, width, move, avoid)):
        ct.place(x, z, 0.0)
        assert ct.minted() and ct._pick is None, ct.window_lbl.text()
        ct.width.setValue(width)
        ct.move.setValue(move)
        if ct._preview is None or not ct._preview["ok"]:
            log(f"    stretch at {ct.center} refused by the cheap laws: {ct.verdict_lbl.text()[:160]}")
            continue
        v = checked(ct)
        if v is not None and v["ok"]:
            point = ct.center
            log(f"  coast {move:+g} at {point}: {ct.verdict_lbl.text()[:200]}")
            accept(ct, "coast")
            text = bar_note(doc)
            log(f"    bar: {text}")
            assert text.startswith("Edited step 1"), text
            card_closed_words(doc, "coast")
            return point, text
        log(f"    stretch at {ct.center} refused: {ct.verdict_lbl.text()[:200]}")
        if n >= 6:
            break
    raise SystemExit("no stretch passed")


def coast_card(doc):
    return doc.open_coast(sync=True) if doc._coast is None or doc._coast.isHidden() else doc._coast


def bar_note(doc):
    """The recipe bar's closing note: its line, or -- when the coast card came back and says it whole -- its tooltip
    (the bar keeps one short line beside the open card; review of the card)."""
    lbl = doc._recipe.status_lbl
    return lbl.toolTip() or lbl.text()


def card_closed_words(doc, what):
    """The card's own line once its island edit closed (review of the card): the bar's note, said whole -- the write
    landed -- and the bar's one short line."""
    text, note = doc._coast.verdict_lbl.text(), bar_note(doc)
    log(f"    card: {text[:160]}")
    assert note.startswith("Edited step 1") and text == note + " Click a coast to shape another stretch.", \
        (what, text, note)
    assert doc._recipe.status_lbl.text() == "Edited step 1: the coast card below says how.", (what, note)


def big_push(doc, row, relief_row, r_relief, avoid):
    """A third stretch, a big push (THE HEADLAND a later stretch will stand on): the widest/deepest the laws take."""
    for width, move in BIG_PUSH:
        try:
            return (*shape_coast(doc, width, move, row, relief_row, r_relief, avoid=avoid), width, move)
        except SystemExit as e:
            log(f"    no big push at {width:g}/{move:+g}: {e}")
    raise SystemExit("no big push passed")


def headland_stretch(doc, row, k):
    """A stretch clicked ON stretch ``k``'s headland -- more than 8u along its new coast from its marker (so the click
    starts a new stretch), its point as far off the coast without stretch ``k`` as the laws take: the stacked case the
    review found a dead end (a Remove of stretch ``k`` refused "pick it on the coast")."""
    import numpy as np
    from ff9mapkit.world import coastedit as CE, sketch as SK
    ring = [tuple(p) for p in CE.ring(row)]
    mk = CE.placed_points(row)[k]
    i = SK.nearest_vertex(ring, *mk)
    without = CE.ring(row, CE.edits_with(row, pick=k, remove=True))
    cands = []
    for s in (9.0, -9.0, 10.0, -10.0, 11.0, -11.0, 12.0, -12.0, 14.0, -14.0):
        x, z = SK._along(ring, i, s)
        if math.hypot(x - mk[0], z - mk[1]) <= CE.PICK_EDIT + 0.5:
            continue
        cands.append((-CE.coast_distance(without, x, z), (x, z)))
    cands.sort()
    ct = coast_card(doc)
    for off, (x, z) in cands:
        for width, move in HEADLAND:
            ct.place(x, z, 0.0)
            assert ct.minted() and ct._pick is None, ct.window_lbl.text()
            ct.width.setValue(width)
            ct.move.setValue(move)
            if ct._preview is None or not ct._preview["ok"]:
                log(f"    headland stretch at {ct.center} refused by the cheap laws: {ct.verdict_lbl.text()[:160]}")
                continue
            v = checked(ct)
            if v is not None and v["ok"]:
                point = ct.center
                d0 = CE.coast_distance(without, *point)
                log(f"  headland stretch {move:+g}/{width:g} at {point}, {d0:.1f} u off the coast without stretch "
                    f"{k + 1}: {ct.verdict_lbl.text()[:160]}")
                accept(ct, "headland")
                text = bar_note(doc)
                log(f"    bar: {text}")
                assert text.startswith("Edited step 1"), text
                card_closed_words(doc, "headland")
                return point, d0, text
            log(f"    headland stretch at {ct.center} refused: {ct.verdict_lbl.text()[:200]}")
    raise SystemExit("no headland stretch passed")


def remove_stretch(doc, row, k):
    """Pick stretch ``k`` by its marker, Remove, Check, Accept: the stretches after it keep their place along the
    coast (``coastedit.carry_later``)."""
    from ff9mapkit.world import coastedit as CE
    ct = coast_card(doc)
    ct.place(*CE.placed_points(row)[k], 0.0)
    assert ct.minted() and ct._pick == k, (ct._pick, ct.window_lbl.text())
    ct.remove_btn.click()
    v = checked(ct)
    log(f"  remove stretch {k + 1}: {ct.verdict_lbl.text()[:220]}")
    assert v is not None and v["ok"], ct.verdict_lbl.text()
    carried = ct._edit_plan()[1]
    accept(ct, "remove")
    text = bar_note(doc)
    log(f"    bar: {text}")
    assert text.startswith("Edited step 1"), text
    card_closed_words(doc, "remove")
    return text, carried


def snapshot(doc, label, states):
    from ff9mapkit.world import draft as D
    d = doc._recipe.draft()
    h = D.history(d)
    states.append({"label": label, "files": world_files(d), "recipe": doc._recipe.recipe_text()
                   if h["cursor"] else "", "rows": D.recipe_rows(d), "cursor": h["cursor"]})
    log(f"  state {label}: {len(states[-1]['files'])} world files, {h['cursor']} steps")


def fuse(recipe_text, disc, root):
    """world-fuse of a recipe into a fresh draft of the source: the bar's own fuse argv."""
    from ff9mapkit.world import draft as D
    root = guard(root)
    if root.exists():
        shutil.rmtree(root)
    d = D.ensure_draft(SOURCE, game=GAME, root=root, disc=disc)
    if recipe_text:
        rec = root / "recipe.toml"
        rec.write_text(recipe_text, encoding="utf-8")
        argv = [sys.executable, "-m", "ff9mapkit", "--game", str(GAME), "world-fuse", str(rec), "--mod-folder",
                str(d), "--allow-overwrite"] + (["--target-disc", str(disc), "--all-sea-target"] if disc != 1 else [])
        t0 = time.time()
        r = subprocess.run(argv, cwd=KIT, capture_output=True, text=True, timeout=3600,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        log(f"    fuse: rc {r.returncode} in {time.time() - t0:.1f} s")
        if r.returncode:
            # world-fuse REFUSED this state's recipe: the state cannot equal it (a break lands here too)
            log("      " + (r.stdout + r.stderr).strip().splitlines()[-1][:300])
            return {"<world-fuse refused>": f"rc {r.returncode}"}
    return world_files(d)


def run_case(name):
    disc, kind = CASES[name]
    work = guard(OUT / name)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    log(f"\n== {name}: disc {disc}, a {kind} island")
    app, doc, runners = make_doc(work / "drafts", disc)
    states = []
    from ff9mapkit.world import draft as D
    t0 = time.time()
    # the draft as made (the island card's first Check makes it): its bytes are the undo walk's end
    island = add_island(doc, disc, kind)
    snapshot(doc, "island", states)
    relief = "mountain" if kind == "rolled" else "forest"
    from ff9mapkit.world import coastedit as CE
    import numpy as np
    centre = tuple(float(v) for v in (island.get("center") or np.mean(CE.ring(island), axis=0)))
    rel_row = add_relief(doc, relief, centre)
    snapshot(doc, relief, states)
    r_rel = relief_extent(relief)
    p1, bar1 = shape_coast(doc, *PUSH, island, rel_row, r_rel)
    snapshot(doc, "push out", states)
    row1 = D.recipe_rows(doc._recipe.draft())[0]
    assert row1["coast_edits"] == [[p1[0], p1[1], PUSH[0], PUSH[1]]], row1
    p2, bar2 = shape_coast(doc, *PULL, row1, rel_row, r_rel, avoid=[(p1[0], p1[1], PUSH[0])])
    snapshot(doc, "pull in", states)
    row2 = D.recipe_rows(doc._recipe.draft())[0]
    assert row2["coast_edits"] == [[p1[0], p1[1], PUSH[0], PUSH[1]], [p2[0], p2[1], PULL[0], PULL[1]]], row2
    bar = doc._recipe
    for label in ("undo 1", "undo 2"):
        bar.undo_btn.click()
        snapshot(doc, label, states)
    for label in ("redo 1", "redo 2"):
        bar.redo_btn.click()
        snapshot(doc, label, states)
    # THE STACKED PHASE (review of the card): a big push, a stretch clicked on ITS headland, then the big push taken
    # out -- the headland stretch keeps its place along the coast (coastedit.carry_later) -- then Undo and Redo
    p3, bar3, w3, m3 = big_push(doc, row2, rel_row, r_rel,
                                avoid=[(p1[0], p1[1], PUSH[0]), (p2[0], p2[1], PULL[0])])
    snapshot(doc, "big push", states)
    row3 = D.recipe_rows(doc._recipe.draft())[0]
    assert row3["coast_edits"][:2] == row2["coast_edits"] and row3["coast_edits"][2] == [p3[0], p3[1], w3, m3], row3
    p4, off4, bar4 = headland_stretch(doc, row3, 2)
    snapshot(doc, "on the headland", states)
    row4 = D.recipe_rows(doc._recipe.draft())[0]
    assert len(row4["coast_edits"]) == 4, row4
    bar5, carried = remove_stretch(doc, row4, 2)
    snapshot(doc, "big push removed", states)
    row5 = D.recipe_rows(doc._recipe.draft())[0]
    from ff9mapkit.world import sketch as SK
    e4 = row4["coast_edits"][3]
    i4 = SK.nearest_vertex([tuple(p) for p in CE.ring(row4, row4["coast_edits"][:3])], e4[0], e4[1])
    e5 = row5["coast_edits"][2]
    stays = {"rows": row5["coast_edits"][:2] == row2["coast_edits"] and len(row5["coast_edits"]) == 3,
             "carried": carried == [3], "same ring point": SK.nearest_vertex(
                 [tuple(p) for p in CE.ring(row5, row5["coast_edits"][:2])], e5[0], e5[1]) == i4,
             "its width and move": e5[2:] == e4[2:], "on the coast": CE.coast_distance(
                 CE.ring(row5, row5["coast_edits"][:2]), e5[0], e5[1]) < 0.1}
    log(f"  the headland stretch {e4} -> {e5}: {stays}")
    bar.undo_btn.click()
    snapshot(doc, "undo 3", states)
    bar.redo_btn.click()
    snapshot(doc, "redo 3", states)
    took = round(time.time() - t0, 1)
    fresh = fuse("", disc, work / "fresh")
    # THE ACCEPTANCE: each state's bytes == world-fuse of its recipe (each recipe composed once)
    composed, verdicts = {}, []
    for n, st in enumerate(states):
        key = st["recipe"]
        if key not in composed:
            composed[key] = fresh if not key else fuse(key, disc, work / f"fuse{len(composed)}")
        want = composed[key]
        diff = sorted(k for k in set(want) | set(st["files"]) if want.get(k) != st["files"].get(k))
        verdicts.append({"state": st["label"], "steps": st["cursor"], "files": len(st["files"]), "equal": not diff,
                         "diff": diff[:12]})
        log(f"  {st['label']:<9} == world-fuse of its recipe: {not diff}" + (f" ({len(diff)} differ: {diff[:4]})"
                                                                            if diff else ""))
    by = {s["label"]: s for s in states}
    walks = {"undo 2 is the draft as made": by["undo 2"]["files"] == fresh,
             "redo 2 is the edited draft": by["redo 2"]["files"] == by["pull in"]["files"],
             "redo 1 is undo 1": by["redo 1"]["files"] == by["undo 1"]["files"],
             # (an edit rewrites its step in place: Undo takes the last STEP off -- the relief -- not the edit)
             "undo 3 is the island without its relief": by["undo 3"]["cursor"] == 1
             and by["undo 3"]["rows"] == by["big push removed"]["rows"][:1],
             "redo 3 is the removal": by["redo 3"]["files"] == by["big push removed"]["files"],
             **{f"the headland stretch: {k}": v for k, v in stays.items()}}
    for k, v in walks.items():
        log(f"  {k}: {v}")
    jobs = {k: r.times for k, r in runners.items()}
    res = {"case": name, "disc": disc, "kind": kind, "island": island, "relief": rel_row,
           "edits": row2["coast_edits"], "bar_after_push": bar1, "bar_after_pull": bar2, "states": verdicts,
           "stacked": {"big_push": row3["coast_edits"][2], "headland": e4, "headland_off_bare_u": round(off4, 2),
                       "after_removal": e5, "bar_after_removal": bar5},
           "walks": walks, "ok": all(v["equal"] for v in verdicts) and all(walks.values()), "card_s": took,
           "jobs": jobs}
    for t in doc._carry_tools():
        t.close_tool()
    return res


def main(only=""):
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in CASES:
        if only and only not in name:
            continue
        try:
            results[name] = run_case(name)
        except (SystemExit, AssertionError) as e:        # a step the card could not take: not ok, said, never
            log(f"  {name} STOPPED: {e!r}")              # a crash that leaves a stale result behind
            results[name] = {"case": name, "ok": False, "error": repr(e)[:600], "states": [], "walks": {},
                             "card_s": None}
        guard(OUT / "result.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    summ = {n: {"ok": r["ok"], "states": f"{sum(v['equal'] for v in r['states'])}/{len(r['states'])}",
                "walks": all(r["walks"].values()), "card_s": r["card_s"], **({"error": r["error"]} if "error" in r
                                                                             else {})} for n, r in results.items()}
    log(json.dumps(summ, indent=1))
    guard(OUT / "result.json").write_text(json.dumps({"summary": summ, "cases": results}, indent=1, default=str),
                                          encoding="utf-8")
    return summ


def run_break(only="disc9-rolled"):
    """Run ``only`` on a copy of the package carrying :data:`BREAK`, in its own process: it must NOT come out ok."""
    root = guard(OUT / "broken")
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    rel, old, new = BREAK
    f = root / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(old) == 1, src.count(old)
    f.write_text(src.replace(old, new), encoding="utf-8")
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--only", only], cwd=WT, text=True,
                       capture_output=True, env=dict(os.environ, C38_KIT=str(root), PYTHONDONTWRITEBYTECODE="1"))
    log(r.stdout[-3000:])
    if r.returncode:
        log(r.stderr[-3000:])
    res = json.loads((OUT / "broken-run" / "result.json").read_text(encoding="utf-8"))
    caught = not all(v["ok"] for v in res["summary"].values())
    stopped = {n: v["error"] for n, v in res["summary"].items() if "error" in v}
    log(f"BREAK {rel}: {'CAUGHT' if caught else 'MISSED'}" + (f" (STOPPED, not by the byte compare: {stopped})"
                                                              if stopped else " (by the byte compare)"))
    guard(OUT / "break.json").write_text(json.dumps({"break": BREAK, "only": only, "caught": caught,
                                                     "summary": res["summary"]}, indent=1), encoding="utf-8")
    return caught


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--break" in a:
        sys.exit(0 if run_break(a[a.index("--only") + 1] if "--only" in a else "disc9-rolled") else 1)
    main(a[a.index("--only") + 1] if "--only" in a else "")
