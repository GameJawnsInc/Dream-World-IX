"""Rung C29: the story card's building and entrance -- a block's building removed and its entrance closed when the
story says so -- proven in game by the harness.

    py studies/overworld-editor/c29_lab.py build     # the card's two calls into a lab draft; I2 recipe; predictions
    py studies/overworld-editor/c29_lab.py run       # promote, in game B0-B1 + E1-E0, revert, close the game

THE EDITS. The card's two Accepts, each ONE call (the argv ``storyedit.command`` builds), into one LAB draft, both on
story flag 8712:
  BUILDING  ``world-forms --building2 6 12 none --when <flag 8712>``: block (6,12)'s stock building (terrain round
            7's cell A, a walkable roof over a hole in the ground) is removed in form 2, its hole filled from the
            ground round it; the verb arms the block (its ``Form.txt``) on discs 1 and 4 in the same call.
  ENTRANCE  ``world-forms --entrance2 18 12 off --when <flag 8712>``: block (18,12)'s entrance (the Ice Cavern, terrain
            round 8's cell) closes in form 2. Disc 4's own ground has no entrance there: the verb refuses disc 4,
            arms disc 1 only and says so.
Until the flag is set the game shows stock on both blocks.

THE PREDICTIONS (c29_prep.json, written by ``build`` before ``run``; tolerance TOL). The building from the kit's own
ground query over the stack with the draft standing in for the live folder: Before (``RenderSite.form`` 1) and After
(``form`` 2: its Terrain2, and the Object2 blank in for its Object, rung C29) at round 7's read points R1/R2 (the
roof), W (the plaza) and ctl (the same block, off the building). The entrance from round 8's walk: 9u south from
5.9u north of the tile. In game (C27's stock route to the world at scenario 4000, then one attached session):
  B0 reload with flag 8712 CLEARED: R1/R2/W/ctl at Before (the roof stands); the log arms Block[6][12], no switch;
  B1 reload with the flag SET: R1/R2/W at After (the roof gone, the fill under him), ctl as before; the log switches
     Block[6][12] to form 2;
  E1 reload with the flag SET, face south, walk onto the tile: no prompt, Confirm does nothing -- he STAYS on the world
     map (the log switches Block[18][12] to form 2);
  E0 THE CONTROL, last because it leaves the world: the same walk with the flag CLEARED: Confirm ENTERS field 300 (the
     Ice Cavern) -- without it E1 could not be credited to the flag (an entrance dead at this scenario stays too).
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_lab as C1                                                    # noqa: E402  (the paths, the ground probe)
import c2_lab as C2                                                    # noqa: E402  (the shell steps, the promote)
import c5u_lab as U                                                    # noqa: E402  (the kit call)
import c27_lab as C27                                                  # noqa: E402  (the stack, the json reader)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE = "FF9CustomMap-world"
FLAG = 8712
BUILDING, ENTRANCE = (6, 12), (18, 12)
POINTS = {"R1": (394.19, -796.8), "R2": (393.19, -796.3), "W": (394.69, -800.3), "ctl": (431.37, -823.61)}
WALK = {"start": (1197.37, -789.63), "bearing": 270.0, "distance": 9.0, "onto_tile_z": -795.5}
HOME = (288.37, -544.29)                                               # C27's site: open flat ground to face from
FIELD = 300                                                            # the Ice Cavern
OUT = HERE / "out" / "c29_lab"
PREP = HERE / "out" / "c29_prep.json"
RESULT = HERE / "out" / "c29_result.json"
TOL = 0.15


def _centre(cell):
    return 64.0 * cell[0] + 32.0, -(64.0 * cell[1] + 32.0)


def build():
    import dataclasses
    from ff9mapkit.world import draft as D, forms as F, recipe as RC, render as R, storyedit as SE
    if OUT.exists():
        shutil.rmtree(OUT)
    when = F.flag_condition(FLAG)
    names, live = C27._sites()
    for cell in (BUILDING, ENTRANCE):
        assert cell not in F.SWITCHABLE
        held = [f"{n}/{p.name}" for n in names for d in (1, 4)
                for p in (GAME / n / f"FF9_Data/WorldMap/Disc{d}/0_1/r{cell[1]}").glob(f"Block[[]{cell[0]}][[]{cell[1]}]*")]
        assert not held, f"a folder overrides {cell} already: {held}"
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts")
    cards = {"building": SE.command(str(draft), _centre(BUILDING), change="building", when=when, building="none",
                                    dry_run=False),
             "entrance": SE.command(str(draft), _centre(ENTRANCE), change="entrance", when=when, entrance="off",
                                    dry_run=False)}
    receipts = {}
    for k, card in cards.items():
        r = U._kit(["--game", str(GAME)] + card)                       # the card's Accept: ONE call each
        receipts[k] = r.stdout[-1500:]
        print(f"{k}: {' '.join(card[3:])}\n{r.stdout[-900:]}")
    edits = sorted(D.edits(draft))
    print(f"the draft edited {len(edits)}: {edits}")
    # the building arms both discs; disc 4's own ground has no entrance on (18,12), so the verb refuses it there and
    # arms disc 1 only (the card says so: "disc 4 keeps this block as it is")
    for cell, discs in ((BUILDING, (1, 4)), (ENTRANCE, (1,))):
        for d in (1, 4):
            got = F.custom_condition(draft, d, *cell)
            assert got == (when if d in discs else None), (cell, d, got)
            t2 = f"FF9_Data/WorldMap/Disc{d}/0_1/r{cell[1]}/Block[{cell[0]}][{cell[1]}] Terrain2.ff9mesh"
            assert (t2 in edits) == (d in discs), (t2, d)
    for d in (1, 4):
        assert f"FF9_Data/WorldMap/Disc{d}/0_1/r12/Block[6][12] Object2.ff9mesh" in edits, d
    assert not [e for e in edits if e.endswith(" Terrain.ff9mesh") or e.endswith(" Object.ff9mesh")], \
        "a form-1 part was written: until the flag is set the game must show stock"
    # I2: the two story rows through world-fuse into a second draft write the same files
    rows = [RC.row_for(SE.command("-", _centre(BUILDING), change="building", when=when, dry_run=False)),
            RC.row_for(SE.command("-", _centre(ENTRANCE), change="entrance", when=when, entrance="off", dry_run=False))]
    assert [r["table"] for r in rows] == ["building2", "entrance2"], rows
    recipe = OUT / "story.toml"
    recipe.write_text(RC.dumps(rows), encoding="utf-8")
    composed = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "composed")
    U._kit(["--game", str(GAME), "world-fuse", str(recipe), "--mod-folder", str(composed)])

    def files(root):
        return {e: (root / e).read_bytes() for e in edits}
    same = files(draft) == files(composed) and sorted(D.edits(composed)) == edits
    print(f"I2 the recipe rows: {'IDENTICAL' if same else 'DIFFERS'} over {len(edits)} files")
    assert same
    # the building's predictions: Before (form 1) and After (form 2), the draft standing in for the live folder
    stack = tuple(draft if n == SOURCE else GAME / n for n in names)
    dnames = [draft.name if n == SOURCE else n for n in names]
    before = R.RenderSite(cells=(), disc=1, game=GAME, stack=stack)
    after = dataclasses.replace(before, form=2)
    targets = []
    for key, (x, z) in POINTS.items():
        b, a, w = (C1._ground(s, x, z, n) for s, n in ((before, dnames), (after, dnames), (live, names)))
        targets.append({"key": key, "x": x, "z": z, "live_y": w["stand_y"], "before_y": b["stand_y"],
                        "after_y": a["stand_y"], "drop": round(b["stand_y"] - a["stand_y"], 3),
                        "before_part": b.get("part"), "after_part": a.get("part")})
        t = targets[-1]
        print(f"  {key:>3} at {x}, {z}: today {t['live_y']:.3f}, before {t['before_y']:.3f} ({t['before_part']}), "
              f"after {t['after_y']:.3f} ({t['after_part']})")
    tg = {t["key"]: t for t in targets}
    assert all(abs(t["before_y"] - t["live_y"]) <= 1e-6 for t in targets), "the draft moved the form-1 ground"
    assert tg["R1"]["drop"] >= 2.0 and tg["R2"]["drop"] >= 2.0, "the roof is not gone in the After view"
    assert abs(tg["ctl"]["drop"]) <= 1e-6, tg["ctl"]
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "draft": str(draft), "flag": FLAG, "when": when, "cards": cards,
           "receipts": receipts, "edits": edits, "I2": {"identical": same, "rows": rows}, "stack": names,
           "tolerance": TOL, "targets": targets, "walk": WALK, "home": HOME, "field": FIELD}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    log = GAME / "Memoria.log"
    tg = {t["key"]: t for t in prep["targets"]}
    heads = ("Block[6][12]", "Block[18][12]")
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}, "logs": {}}

    def mark():
        return log.stat().st_size if log.is_file() else 0

    def since(m):
        text = log.read_bytes()[m:].decode("utf-8", "replace") if log.is_file() else ""
        return [ln.strip() for ln in text.splitlines() if any(h in ln for h in heads) or "[ff9mapkit s170]" in ln]

    def building(s, key, on):
        from world_reload import reload_and_teleport
        m = mark()
        out = {"reload": reload_and_teleport(s, *POINTS["R1"], shot=f"c29-{key}", flag=(FLAG, on))}
        for k, (x, z) in POINTS.items():
            s.teleport(x, z)
            st = s.world_settle()
            out[k] = st.world_y
        rec["steps"][key], rec["logs"][key] = out, since(m)
        print(f"{key}: " + ", ".join(f"{k} {out[k]}" for k in POINTS))

    def entrance(s, key, on):
        from harness import HarnessError
        from world_reload import reload_and_teleport
        m = mark()
        out = {"reload": reload_and_teleport(s, *HOME, flag=(FLAG, on))}
        face = s.world_face(WALK["bearing"], home=HOME, tolerance=2.0)
        s.teleport(*WALK["start"])
        s.world_settle()
        s.wait_frames(15)
        got = s.world_approach(WALK["bearing"], WALK["distance"], speed=face.get("speed"), burst_frames=6)
        trace = [{k: r.get(k) for k in ("x", "z", "y", "progress", "ui")} for r in got.get("trace", [])]
        zs = [r["z"] for r in trace if r.get("z") is not None]
        out.update(outcome=got["outcome"], trace=trace, min_z=min(zs) if zs else None)
        if got["outcome"] != "left_world":
            s.wait_frames(20)
            out["prompt_shot"] = str(s.shot(f"c29-{key}-tile"))
            s.press("confirm")
        try:
            s.wait_for(lambda st: st.field_id == FIELD and not st.on_world, timeout=20, what=f"field {FIELD}")
        except HarnessError:
            pass
        s.wait_frames(30)
        st = s.state
        out["end"] = {"field": st.field_id, "on_world": st.on_world, "world": st.world_id}
        out["entered"] = st.field_id == FIELD and not st.on_world
        if out["entered"]:
            out["field_shot"] = str(s.shot(f"c29-{key}-field"))
        rec["steps"][key], rec["logs"][key] = out, since(m)
        print(f"{key}: {got['outcome']} min z {out['min_z']}, end {out['end']}, entered {out['entered']}")

    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c29-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c29-lab", attach=True, verbose=False) as s:
                    rec["run_dir"] = str(s.run_dir)
                    building(s, "B0-before", False)
                    building(s, "B1-after", True)
                    entrance(s, "E1-closed", True)
                    entrance(s, "E0-control", False)
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        rec["revert"] = C2._promote(prep, "--revert")                 # never leave the lab's story change live
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c29-quit"], 300)
        rec["quit_rc"] = q.returncode                                  # 1 = "proved-nothing": no checks recorded
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    st = rec["steps"]

    def near(key, k, want):
        y = (st.get(key) or {}).get(k)
        return y is not None and abs(y - want) <= TOL

    def armed(key, head):
        return any("armed " + head in ln for ln in rec["logs"].get(key) or [])

    def switched(key, head):
        return any(head + " switched to form 2" in ln for ln in rec["logs"].get(key) or [])

    b, e = "Block[6][12]", "Block[18][12]"
    e1, e0 = st.get("E1-closed") or {}, st.get("E0-control") or {}
    rec["verdict"] = {
        "B0": all(near("B0-before", k, tg[k]["before_y"]) for k in POINTS) and armed("B0-before", b)
              and not switched("B0-before", b),
        "B1": all(near("B1-after", k, tg[k]["after_y"]) for k in POINTS) and switched("B1-after", b),
        "E1": (e1.get("entered") is False and e1.get("outcome") != "left_world" and e1.get("min_z") is not None
               and e1["min_z"] <= WALK["onto_tile_z"] and switched("E1-closed", e)),
        "E0": e0.get("entered") is True and armed("E0-control", e) and not switched("E0-control", e),
        "revert": (rec.get("revert") or {}).get("rc") == 0,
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
