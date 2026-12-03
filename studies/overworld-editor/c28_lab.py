"""Rung C28: the story card -- ground that changes when the story does -- proven in game by the harness.

    py studies/overworld-editor/c28_lab.py build     # the card's one call into a lab draft; I2 recipe; predictions
    py studies/overworld-editor/c28_lab.py run       # promote, in game S0-S4, revert, close the game

THE EDIT. The story card's one call, ``world-terrain --form 2 --when <flag 8712>`` (the argv
``terrainedit.command(..., when=flag_condition(8712))`` builds), a raise of 4 over radius 14 at C27's site (block
(4, 8)'s centre, 288, -544: the flattest stock block no folder overrides), into a LAB draft. It writes the block's
``Terrain2`` and ``Form.txt`` on disc 1 and, by the verb's own replay, on disc 4. The block's form-1 ``Terrain`` is
not written: until the flag is set the game shows stock.

THE PREDICTIONS (c28_prep.json, written by ``build`` before ``run``; tolerance TOL), from the kit's own ground query
over the stack with the draft standing in for the live folder: Before (``RenderSite.form`` 1) and After (``form``
2, the World tab's Story switch). In game (C27's stock route to the world, then):
  S0 world_reload.py C --flag 8712 0 (the card's Show before): the party at Before (stock); Memoria.log arms the
     block (s92 "armed Block[4][8]") and does NOT switch it;
  S1 THE CONTROL: the flag set with NO reload, teleported to C again: still Before (the engine decides a block's
     form once per world load; without this, S2 could not be credited to the flag and the reload);
  S2 world_reload.py C --flag 8712 1 (Show after): the party at After; the log switches the block to form 2;
  S3 world_reload.py O (4u outside the rim) --flag 8712 1: the ground there is where it was;
  S4 world_reload.py C --flag 8712 0: Before again, and no switch in the log.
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
import c5u_lab as U                                                    # noqa: E402  (the world hash, the kit call)
import c27_lab as C27                                                  # noqa: E402  (the probes, the json reader)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
SOURCE = "FF9CustomMap-world"
AT, RADIUS, AMOUNT, FLAG = (288.0, -544.0), 14.0, 4.0, 8712
OUT = HERE / "out" / "c28_lab"
PREP = HERE / "out" / "c28_prep.json"
RESULT = HERE / "out" / "c28_result.json"
TOL = 0.15


def _ground(site, x, z, names):
    return C1._ground(site, x, z, names)


def build():
    import dataclasses
    from ff9mapkit.world import draft as D, forms as F, recipe as RC, render as R, terrainedit as TE
    if OUT.exists():
        shutil.rmtree(OUT)
    when = F.flag_condition(FLAG)
    names, live = C27._sites()
    bx, by = int(AT[0] // 64), int(-AT[1] // 64)
    assert (bx, by) not in F.SWITCHABLE
    assert all(not (GAME / n / F.form_sidecar_relpath(1, bx, by)).exists() for n in names), "the block is armed already"
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts")
    card = TE.command(str(draft), AT, op="raise", radius=RADIUS, amount=AMOUNT, dry_run=False, when=when)
    U._kit(["--game", str(GAME)] + card)                              # the card's Accept: ONE call
    edits = sorted(D.edits(draft))
    want = sorted(f"FF9_Data/WorldMap/Disc{d}/0_1/r{by}/Block[{bx}][{by}] {p}" for d in (1, 4)
                  for p in ("Terrain2.ff9mesh", "Form.txt"))
    print(f"the draft edited {len(edits)}: {edits}")
    assert edits == want, (edits, want)
    for d in (1, 4):
        assert F.custom_condition(draft, d, bx, by) == when, d
    # I2: the [[terrain]] story row through world-fuse into a second draft writes the same files
    row = RC.row_for(TE.command("-", AT, op="raise", radius=RADIUS, amount=AMOUNT, dry_run=False, when=when))
    assert (row.get("form"), row.get("when")) == (2, when), row
    recipe = OUT / "story.toml"
    recipe.write_text(RC.dumps([row]), encoding="utf-8")
    composed = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "composed")
    U._kit(["--game", str(GAME), "world-fuse", str(recipe), "--mod-folder", str(composed)])

    def files(root):
        return {e: (root / e).read_bytes() for e in want}
    same = files(draft) == files(composed)
    print(f"I2 the recipe row: {'IDENTICAL' if same else 'DIFFERS'} over {len(want)} files")
    assert same
    # the predictions: Before (form 1) and After (form 2), the draft standing in for the live folder
    stack = tuple(draft if n == SOURCE else GAME / n for n in names)
    dnames = [draft.name if n == SOURCE else n for n in names]
    before = R.RenderSite(cells=(), disc=1, game=GAME, stack=stack)
    after = dataclasses.replace(before, form=2)
    targets = []
    for key, (x, z) in C27._points(AT).items():
        b, a, w = _ground(before, x, z, dnames), _ground(after, x, z, dnames), _ground(live, x, z, names)
        targets.append({"key": key, "x": round(x, 2), "z": round(z, 2), "live_y": w["stand_y"],
                        "before_y": b["stand_y"], "after_y": a["stand_y"], "rise": round(a["stand_y"] - b["stand_y"], 3),
                        "after_walkable": a.get("walkable"), "after_part": a.get("part")})
    tg = {t["key"]: t for t in targets}
    for t in targets:
        print(f"  {t['key']:>2} at {t['x']}, {t['z']}: today {t['live_y']:.3f}, before {t['before_y']:.3f}, after "
              f"{t['after_y']:.3f} (rise {t['rise']:+.3f})")
    assert all(abs(t["before_y"] - t["live_y"]) <= 1e-6 for t in targets), "the draft moved the form-1 ground"
    assert 0.6 * AMOUNT <= tg["C"]["rise"] <= AMOUNT + 1e-6, tg["C"]
    assert all(abs(tg["O" + k]["rise"]) <= 1e-6 for k in C27.COMPASS), "the ground outside the rim moved"
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "draft": str(draft), "at": list(AT), "block": [bx, by],
           "radius": RADIUS, "amount": AMOUNT, "flag": FLAG, "when": when, "card": card, "edits": edits,
           "I2": {"identical": same, "row": row}, "stack": names, "tolerance": TOL, "targets": targets}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    log = GAME / "Memoria.log"
    tg = {t["key"]: t for t in prep["targets"]}
    C, O = (tg["C"]["x"], tg["C"]["z"]), (tg["OS"]["x"], tg["OS"]["z"])
    bx, by = prep["block"]
    head = f"Block[{bx}][{by}]"
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}, "logs": {}}

    def mark():
        return log.stat().st_size if log.is_file() else 0

    def since(m):
        text = log.read_bytes()[m:].decode("utf-8", "replace") if log.is_file() else ""
        return [ln.strip() for ln in text.splitlines() if head in ln or "[ff9mapkit s170]" in ln]

    def reload(key, at, on):
        m = mark()
        r = C2._sh([py, "tools/world_reload.py", f"{at[0]:.2f}", f"{at[1]:.2f}", "--flag", str(FLAG),
                    "1" if on else "0", "--shot", f"c28-{key}"], 600)
        rec["steps"][key], rec["logs"][key] = C27._last_json(r), since(m)
        s = rec["steps"][key]
        print(f"{key}: y {s.get('world_y')} flag {s.get('flag')} world {s.get('world')} error {s.get('error')}")
        for ln in rec["logs"][key]:
            print("   log:", ln[:170])

    def control(key):
        """The flag set with NO reload, teleported to C: the form stays what the last world load decided."""
        sys.path.insert(0, str(REPO / "tools"))
        from harness.session import Session
        try:
            with Session(label="c28-control", attach=True, verbose=False) as s:
                s.flag(FLAG, True)
                s.teleport(*C)
                st = s.world_settle()
                rec["steps"][key] = {"ok": True, "world_y": st.world_y, "world_x": st.world_x, "world_z": st.world_z,
                                     "flag": [FLAG, 1], "shot": str(s.shot("c28-" + key))}
        except Exception as e:                                         # noqa: BLE001 -- the reason is the record
            rec["steps"][key] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        print(f"{key}: y {rec['steps'][key].get('world_y')} (flag set, no reload) {rec['steps'][key].get('error')}")

    rec["promote"] = C2._promote(prep)
    assert rec["promote"]["rc"] == 0, rec["promote"]
    try:
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c28-reach"], 900)
        rec["reach_rc"] = r.returncode
        if r.returncode == 0:
            reload("S0-before", C, False)
            control("S1-control")
            reload("S2-after", C, True)
            reload("S3-outside", O, True)
            reload("S4-before-again", C, False)
    finally:
        rec["revert"] = C2._promote(prep, "--revert")                 # never leave the lab's story change live
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c28-quit"], 300)
        rec["quit_rc"] = q.returncode                                  # 1 = "proved-nothing": no checks recorded
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    def y(key):
        return (rec["steps"].get(key) or {}).get("world_y")

    def near(key, want):
        return y(key) is not None and abs(y(key) - want) <= TOL

    def armed(key):
        return any("armed " + head in ln for ln in rec["logs"].get(key) or [])

    def switched(key):
        return any(head + " switched to form 2" in ln for ln in rec["logs"].get(key) or [])

    rec["verdict"] = {
        "S0": near("S0-before", tg["C"]["before_y"]) and armed("S0-before") and not switched("S0-before"),
        "S1": near("S1-control", tg["C"]["before_y"]),
        "S2": near("S2-after", tg["C"]["after_y"]) and switched("S2-after"),
        "S3": near("S3-outside", tg["OS"]["after_y"]) and switched("S3-outside"),
        "S4": near("S4-before-again", tg["C"]["before_y"]) and armed("S4-before-again")
              and not switched("S4-before-again"),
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
