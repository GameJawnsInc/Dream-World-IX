"""Rung C30: close the story loop -- a story change on the world map waits on a flag a FIELD sets, the card says
which field, and in game the field sets it and the world follows. No harness flag write anywhere.

    py studies/overworld-editor/c30_lab.py build     # pick a free flag + id, the lab field, the card's call, predictions
    py studies/overworld-editor/c30_lab.py run       # deploy the field, promote, in game S0-S2, revert both, close

THE PIECES.
  THE FLAG  the first bit at or above 15936 that no script the game loads reads or writes (flagwriters + storyseed's
            read census), in the card's range: a flag nothing owns yet, so only the lab field can set it.
  THE FIELD a minimal novel field (no art) at a free scratch id whose ``[startup]`` sets that flag BY NAME
            (``[[flag]] name = "cave_story_set"``), deployed from the MAIN repo (this worktree has no templates).
  THE EDIT  the card's one call, ``world-forms --building2 6 12 none --when <that flag>``, into a lab draft: round
            7's block (6,12), its stock building removed once the flag is set.

THE PREDICTIONS (c30_prep.json, written by ``build``; tolerance TOL):
  P0 before the field is deployed, the card's check (the verb's ``set_by``) WARNS: nothing the game loads sets it;
  P1 after it is deployed, the same check names it: "Set by field <id> (<name>)." (the name the deploy registered:
     ``deploy_field`` registers TEST<id>); ``flags-writers`` agrees;
In game (a new game, C27's stock route to the world at ScenarioCounter 4000, then one attached session):
  S0 on the world as reached: R1/R2/W/ctl at Before (the roof stands); the log arms Block[6][12], no switch;
  S1 ``world_warp`` into the lab field: its Main_Init sets the flag (nothing else does: no ``Session.flag`` call);
  S2 back to the world by the stock route (field 750's exit): R1/R2/W at After (the roof gone), ctl as before; the
     log switches Block[6][12] to form 2. S0 is the control: the same route without the field left it standing.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_lab as C1                                                    # noqa: E402  (the paths, the ground probe)
import c2_lab as C2                                                    # noqa: E402  (the shell steps, the promote)
import c5u_lab as U                                                    # noqa: E402  (the kit call)
import c27_lab as C27                                                  # noqa: E402  (the stack, the json reader)
import c27_reach as R27                                                # noqa: E402  (the stock route's numbers)
import c29_lab as C29                                                  # noqa: E402  (the block, its read points)

GAME, KIT, REPO = C1.GAME, C1.KIT, C1.REPO
MAIN = Path(r"C:\gd\Dream-World-IX")                                   # deploys build with the main repo's kit
SOURCE, MOD = "FF9CustomMap-world", "FF9CustomMap"
BUILDING, POINTS = C29.BUILDING, C29.POINTS
FLAG_FLOOR, ID_RANGE = 15936, range(31330, 31400)
NAME, FLAG_NAME = "STORYSET", "cave_story_set"
OUT = HERE / "out" / "c30_lab"
PREP = HERE / "out" / "c30_prep.json"
RESULT = HERE / "out" / "c30_result.json"
TOL = 0.15


def _free_flag():
    """The first bit >= FLAG_FLOOR in the card's range that no loaded script reads or writes, and no reserved band."""
    from ff9mapkit import flags as FL, flagwriters as FW, storyseed as SS
    from ff9mapkit.eb import EbScript
    from ff9mapkit.world import forms as F
    rows = FW.scan(GAME, cache=FW.default_cache(GAME))
    touched = set()
    for r in rows:
        for w in r["writes"]:
            if "bit" in w:
                touched.add(w["bit"])
            else:
                touched.update(range(8 * w["byte"], 8 * (w["byte"] + w["width"])))
        try:
            touched.update(SS.read_set(EbScript.from_bytes(Path(r["path"]).read_bytes())))
        except Exception:                                              # noqa: BLE001 -- unreadable: no reads known
            pass
    for bit in range(FLAG_FLOOR, F.FLAG_RANGE[1] + 1):
        if bit not in touched and FL.is_safe_custom(bit) and FL.named_word_at(bit) is None:
            return bit, len(rows)
    raise SystemExit("no free flag")


def _free_id():
    from ff9mapkit.deploystack import dictionary_ids_at
    from ff9mapkit.flagwriters import folders_of
    used = set()
    for f in folders_of(GAME):
        used |= set(dictionary_ids_at(GAME / f))
    return next(i for i in ID_RANGE if i not in used)


def _field_toml(fid, bit) -> str:
    return f'''# C30 lab field (studies/overworld-editor/c30_lab.py): its [startup] sets the named story flag a world-map
# story change waits on. No art, no exit: the harness warps in and out. Reverted after the lab.
[field]
id = {fid}
name = "{NAME}"
area = 11

[camera]
pitch = 40

[walkmesh]
quad = [[-1200, -100], [1200, -100], [1200, -2100], [-1200, -2100]]

[player]
spawn = [0, -1900]

[[flag]]
name = "{FLAG_NAME}"
index = {bit}

[startup]
flags = [{{ flag = "{FLAG_NAME}", value = 1 }}]
'''


def _check(draft_root, when, report):
    """The card's check: a dry run of its call against a fresh draft, the verdict JSON back."""
    from ff9mapkit.world import draft as D, storyedit as SE
    d = D.ensure_draft(GAME / SOURCE, game=GAME, root=draft_root)
    card = SE.command(str(d), C29._centre(BUILDING), change="building", when=when, building="none", dry_run=True,
                      report=report)
    U._kit(["--game", str(GAME)] + card)
    return json.loads(Path(report).read_text(encoding="utf-8"))


def build():
    import dataclasses
    from ff9mapkit.world import draft as D, forms as F, render as R, storyedit as SE
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    bit, nscripts = _free_flag()
    fid = _free_id()
    when = F.flag_condition(bit)
    toml = OUT / "storyset.field.toml"
    toml.write_text(_field_toml(fid, bit), encoding="utf-8")
    print(f"the flag {bit} (free in {nscripts} loaded scripts), the lab field {fid} -> {toml}")
    # P0: before the field is deployed, the card warns
    p0 = _check(OUT / "check0", when, OUT / "p0.json")["report"]["set_by"]
    print(f"P0 {p0['state']}: {p0['short']}")
    assert p0["state"] == "warn" and not p0["writers"], p0
    # the card's Accept: one call into the lab draft
    draft = D.ensure_draft(GAME / SOURCE, game=GAME, root=OUT / "drafts")
    card = SE.command(str(draft), C29._centre(BUILDING), change="building", when=when, building="none",
                      dry_run=False)
    U._kit(["--game", str(GAME)] + card)
    edits = sorted(D.edits(draft))
    print(f"the draft edited {len(edits)}: {edits}")
    for d in (1, 4):
        assert F.custom_condition(draft, d, *BUILDING) == when, d
    names, live = C27._sites()
    stack = tuple(draft if n == SOURCE else GAME / n for n in names)
    dnames = [draft.name if n == SOURCE else n for n in names]
    before = R.RenderSite(cells=(), disc=1, game=GAME, stack=stack)
    after = dataclasses.replace(before, form=2)
    targets = []
    for key, (x, z) in POINTS.items():
        b, a = (C1._ground(s, x, z, dnames) for s in (before, after))
        targets.append({"key": key, "x": x, "z": z, "before_y": b["stand_y"], "after_y": a["stand_y"]})
        print(f"  {key:>3}: before {b['stand_y']:.3f}, after {a['stand_y']:.3f}")
    tg = {t["key"]: t for t in targets}
    assert tg["R1"]["before_y"] - tg["R1"]["after_y"] >= 2.0 and abs(tg["ctl"]["before_y"] - tg["ctl"]["after_y"]) < 1e-6
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "flag": bit, "field": fid, "toml": str(toml), "when": when,
           "draft": str(draft), "card": card, "edits": edits, "P0": p0, "targets": targets, "tolerance": TOL}
    PREP.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(f"-> {PREP}")


def _deploy(prep):
    r = C2._sh([sys.executable, "tools/deploy_field.py", prep["toml"], "--id", str(prep["field"]), "--mod-folder",
                MOD], 900, cwd=MAIN)
    return {"rc": r.returncode, "seconds": r.seconds, "out": r.stdout[-1500:], "err": r.stderr[-1500:]}


def _undeploy(prep):
    script = MAIN / "tools" / "scroll_out" / f"revert_deploy_{prep['field']}.py"
    if not script.is_file():
        return {"rc": None, "note": f"no {script.name}"}
    r = C2._sh([sys.executable, str(script)], 600, cwd=MAIN)
    return {"rc": r.returncode, "out": r.stdout[-800:], "err": r.stderr[-800:]}


def run():
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    py = sys.executable
    log = GAME / "Memoria.log"
    tg = {t["key"]: t for t in prep["targets"]}
    head = "Block[{}][{}]".format(*BUILDING)
    bit, fid = prep["flag"], prep["field"]
    rec = {"prep_t": prep["t"], "t": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}, "logs": {}}

    def mark():
        return log.stat().st_size if log.is_file() else 0

    def since(m):
        text = log.read_bytes()[m:].decode("utf-8", "replace") if log.is_file() else ""
        return [ln.strip() for ln in text.splitlines() if head in ln or "flag" in ln.lower() and str(bit) in ln]

    def read_points(s, key):
        out = {}
        for k, (x, z) in POINTS.items():
            s.teleport(x, z)
            out[k] = s.world_settle().world_y
        rec["steps"][key] = out
        print(f"{key}: " + ", ".join(f"{k} {out[k]}" for k in POINTS))

    rec["deploy"] = _deploy(prep)
    try:
        assert rec["deploy"]["rc"] == 0, rec["deploy"]
        p1 = _check(OUT / "check1", prep["when"], OUT / "p1.json")["report"]["set_by"]
        fw = subprocess.run([py, "-m", "ff9mapkit", "--game", str(GAME), "flags-writers", str(bit), "--json"],
                            cwd=KIT, capture_output=True, text=True, timeout=600)
        rec["P1"], rec["flags_writers"] = p1, json.loads(fw.stdout)["flags"][str(bit)]
        print(f"P1 {p1['state']}: {p1['short']} | flags-writers: {rec['flags_writers']['text']}")
        rec["promote"] = C2._promote(prep)
        assert rec["promote"]["rc"] == 0, rec["promote"]
        m0 = mark()
        r = C2._sh([py, "tools/play.py", HERE / "c27_reach.py", "--keep-open", "--label", "c30-reach"], 900)
        rec["reach_rc"] = r.returncode
        rec["logs"]["reach"] = since(m0) or _reach_log(head)
        if r.returncode == 0:
            sys.path.insert(0, str(REPO / "tools"))
            from harness.session import Session
            try:
                with Session(label="c30-lab", attach=True, verbose=False) as s:
                    rec["run_dir"] = str(s.run_dir)
                    read_points(s, "S0-before")
                    s.shot("c30-S0")
                    m1 = mark()
                    st = s.world_warp(fid)
                    s.wait_frames(60)
                    rec["steps"]["S1-field"] = {"field": st.field_id, "shot": str(s.shot("c30-S1-field"))}
                    print(f"S1: in field {st.field_id}")
                    s.warp(R27.BURMECIA, scenario=R27.SCEN)
                    s.wait_frames(45)
                    prior = s.key_prior(R27.BURMECIA)
                    for attempt in range(3):
                        try:
                            s.calibrate_axes(hazards=[R27.EXIT21, R27.DOOR20], recalibrate=attempt > 0, prior=prior)
                            break
                        except Exception:                       # noqa: BLE001 -- c27_reach's own retry
                            if attempt == 2:
                                raise
                            s.warp(R27.BURMECIA, scenario=R27.SCEN)
                            s.wait_frames(90)
                    s.walk_to(*R27.EXIT_GOAL, strict=False, halt_on_transition=True)
                    s.wait_world(timeout=90)
                    s.no_encounters()
                    s.world_settle()
                    rec["logs"]["S2-after"] = since(m1)
                    read_points(s, "S2-after")
                    s.teleport(*POINTS["R1"])
                    s.world_settle()
                    s.shot("c30-S2")
            except Exception as e:                                     # noqa: BLE001 -- the reason is the record
                rec["error"] = f"{type(e).__name__}: {e}"
                print("lab stopped:", rec["error"])
    finally:
        rec["revert"] = C2._promote(prep, "--revert")
        q = C2._sh([py, "tools/play.py", HERE / "a1_quit.py", "--attach", "--label", "c30-quit"], 300)
        rec["quit_rc"] = q.returncode
        for _ in range(30):
            if not C1._game_running():
                break
            time.sleep(1)
        rec["game_closed"] = not C1._game_running()
        rec["undeploy"] = _undeploy(prep)
        RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")

    judge(rec, prep)


def _reach_log(head) -> list:
    """The route's Memoria.log lines for the block, from the harness run's own copy of the log. The game writes a new
    Memoria.log at launch, so a byte mark taken before the launch reads nothing (the first run's S0 said "no log")."""
    runs = sorted((REPO / ".harness-runs").glob("*-c30-reach"))
    if not runs or not (runs[-1] / "Memoria.log").is_file():
        return []
    text = (runs[-1] / "Memoria.log").read_text(encoding="utf-8", errors="replace")
    return [ln.strip() for ln in text.splitlines() if head in ln]


def judge(rec=None, prep=None):
    """The verdicts, from the run's record (``py c30_lab.py judge`` re-judges a finished run)."""
    prep = prep or json.loads(PREP.read_text(encoding="utf-8"))
    rec = rec or json.loads(RESULT.read_text(encoding="utf-8"))
    tg = {t["key"]: t for t in prep["targets"]}
    head = "Block[{}][{}]".format(*BUILDING)
    fid = prep["field"]
    st = rec["steps"]
    if not rec["logs"].get("reach"):
        rec["logs"]["reach"] = _reach_log(head)

    def near(key, k, want):
        y = (st.get(key) or {}).get(k)
        return y is not None and abs(y - want) <= TOL

    def armed(key):
        return any("armed " + head in ln for ln in rec["logs"].get(key) or [])

    def switched(key):
        return any(head + " switched to form 2" in ln for ln in rec["logs"].get(key) or [])

    p1 = rec.get("P1") or {}
    named = (p1.get("writers") or [{}])[0]
    rec["verdict"] = {
        "P0": prep["P0"]["state"] == "warn",
        # the deploy registers the field under its own name (deploy_field: TEST<id>); the card names THAT field
        "P1": p1.get("state") == "ok" and named.get("field") == fid and named.get("kind") == "field"
              and p1.get("short", "").startswith(f"Set by field {fid} ("),
        "S0": all(near("S0-before", k, tg[k]["before_y"]) for k in POINTS) and armed("reach")
              and not switched("reach"),
        "S1": (st.get("S1-field") or {}).get("field") == fid,
        "S2": all(near("S2-after", k, tg[k]["after_y"]) for k in POINTS) and switched("S2-after"),
        "revert": (rec.get("revert") or {}).get("rc") == 0,
        "undeploy": (rec.get("undeploy") or {}).get("rc") == 0,
        "quit": rec.get("game_closed") is True,
    }
    RESULT.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    print(rec["verdict"])
    print(f"-> {RESULT}")
    return rec["verdict"]


if __name__ == "__main__":
    fn = {"build": build, "run": run, "judge": judge}.get((sys.argv[1:2] or [""])[0])
    if fn is None:
        raise SystemExit(__doc__)
    fn()
