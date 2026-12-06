"""Rung C38's put-back: a coast edit on a minted island with relief on it, through the REAL RecipeBar edit of the
island step -- the map's island-edit lab (c38map/island-edit/lab.py), run on coast edits.

A blank-world draft (disc 9) gets a drawn island, then a mountain, a forest and a hill on it, each through its card's
own command, Check (the dry run) and Accept, recorded as a step (draft.begin_step / commit_step with recipe.row_for of
the same argv: the card's Accept, emulated with its own pieces). That draft is kept (ORIG). Each edit then starts from
a fresh copy of ORIG: the bar's Edit on step 1 (the island), the card's Accept of the island with the edit
(``islandedit.command(coast_edits=)``), then the bar's put-back (``edit_accepted``): each later step is replayed from
its record where no block it reads changed, else composed again by world-fuse -- a step that refuses cancels the edit
and the bar says so.

  FAR edits      a stretch of coast clear of every relief footprint: each must put the relief back, no refusal.
  CONSUMING      a stretch pulled in under a relief step's ground: the edit must refuse in words (the island card's
                 own refusal, or the bar's: "on the new ground, <step> refuses ...").

Everything is written under out/perf/coastedit/putback/; the install is read, never written. The bar runs offscreen
with a synchronous runner (one subprocess per job, as QProcessRunner would). The map measured 1 of 5 island-outline
edits putting their relief back, without the pins.

    py studies/overworld-editor/perf/coast_edit_identity.py putback [--only build|SUBSTR]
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

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
KIT = Path(os.environ.get("C38_KIT") or (WT / "ff9mapkit")).resolve()
if str(KIT) not in sys.path:
    sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SOURCE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "coastedit" / "putback"
ORIG = OUT / "orig"
STATE = OUT / "state.json"
CENTRE = (800.0, -672.0)
SKETCH = [(725.0, -680.0), (745.0, -735.0), (800.0, -752.0), (860.0, -735.0), (878.0, -672.0), (850.0, -610.0),
          (790.0, -595.0), (740.0, -625.0)]
SEEDS = (7, 17, 3, 11, 5)
MASSIF, CANOPY = "0,0", (15, 15)
HILL = {"height": 4.2, "radius": 18.0}
ANCHORS = {"mountain": (CENTRE[0] + 32.0, CENTRE[1] - 22.0), "forest": (CENTRE[0] - 30.0, CENTRE[1] - 20.0),
           "hill": (CENTRE[0] - 4.0, CENTRE[1] + 34.0)}
B9 = ["--target-disc", "9"]
ISLAND_BLANK = ["--target-disc", "9", "--all-sea-target"]


def log(*a):
    print(*a, flush=True)


def guard(p) -> Path:
    p = Path(p).resolve()
    assert not p.is_relative_to(GAME.resolve()), f"refusing to write under the install: {p}"
    return p


def kit(argv, report=None):
    argv = ["--game", str(GAME)] + [str(a) for a in argv]
    if report is not None:
        argv += ["--report-json", str(report)]
    t0 = time.time()
    r = subprocess.run([sys.executable, "-m", "ff9mapkit"] + argv, cwd=KIT, capture_output=True, text=True,
                       timeout=1800, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    out = {"rc": r.returncode, "out": r.stdout[-1500:], "err": r.stderr[-800:], "s": round(time.time() - t0, 1)}
    if report is not None and Path(report).is_file():
        out["report"] = json.loads(Path(report).read_text(encoding="utf-8"))
    return out


def world_files(root: Path) -> dict:
    base = Path(root) / "FF9_Data" / "WorldMap"
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and ".bak-" not in p.name and p.name != "world_manifest.json"}


def soup(draft):
    from ff9mapkit.world import forestedit as FE, interior as IN
    from ff9mapkit.workspace.worldforest import WHOLE_MAP
    return FE.SoupIndex(IN.soup_from_blocks(IN.read_deployed_blocks(str(draft), near=WHOLE_MAP[0],
                                                                    reach=WHOLE_MAP[1], game=GAME, target_disc=9)))


# ---------------------------------------------------------------- the card's Accept, emulated with its own pieces
def card_accept(draft, cmd_fn, blank, tag):
    from ff9mapkit.world import draft as D, recipe as RC
    from ff9mapkit.world.forestedit import read_verdict
    rep = guard(OUT / "reports" / f"{tag}-check.json")
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.unlink(missing_ok=True)
    chk = kit(cmd_fn(draft, True, None) + blank, report=rep)
    v = read_verdict(rep)
    if not (v and v.get("ok")):
        return {"ok": False, "check": chk, "verdict": v}
    row = RC.row_for(cmd_fn("-", False, None))
    cells = [tuple(b) for b in v.get("blocks") or []] or RC.row_cells(row)
    D.begin_step(draft, cells)
    rep2 = guard(OUT / "reports" / f"{tag}-accept.json")
    rep2.unlink(missing_ok=True)
    acc = kit(cmd_fn(draft, False, None) + blank, report=rep2)
    v2 = read_verdict(rep2)
    if v2 and v2.get("ok"):
        D.commit_step(draft, row, RC.label(row))
        return {"ok": True, "row": row, "check_s": chk["s"], "accept_s": acc["s"], "cells": cells, "verdict": v2}
    D.abort_step(draft)
    return {"ok": False, "accept": acc, "verdict": v2}


def island_cmd(seed, coast_edits=None):
    from ff9mapkit.world import islandedit as IE
    return lambda target, dry, report: IE.command(target, None, seed=float(seed), sketch=SKETCH, dry_run=dry,
                                                  report=report, coast_edits=coast_edits)


def place_feature(name, draft, keep_clear):
    from ff9mapkit.world import forestedit as FE, hilledit as HE, mountainedit as ME
    ix = soup(draft)
    if name == "mountain":
        ol = ME.outline(MASSIF, game=GAME)
        r = ol.r_rim

        def lawful(p):
            _t, rim = ME.placed(ol, p, ground_y=3.2)
            return ME.footprint_preview(ix, p, rim[:, [0, 2]], ol.r_rim)["ok"] \
                and ix.ground_y(p[0] - ol.r_rim - 5.0, p[1]) is not None

        def cmd(p):
            return lambda t, dry, rep: ME.command(t, p, MASSIF, reach=ME.reach_for(ol.r_rim), dry_run=dry, report=rep)
    elif name == "forest":
        ol = FE.outline(CANOPY, game=GAME)
        r = float(max(math.hypot(x, z) for x, _y, z in ol.rim))

        def lawful(p):
            _t, rim = FE.placed(ol, p, ground_y=3.2)
            return FE.footprint_preview(ix, rim[:, [0, 2]])["ok"]

        def cmd(p):
            return lambda t, dry, rep: FE.command(t, p, CANOPY, dry_run=dry, report=rep)
    else:
        r = HILL["radius"]

        def lawful(p):
            return HE.preview(ix, p, HILL["height"], HILL["radius"])["ok"]

        def cmd(p):
            return lambda t, dry, rep: HE.command(t, p, dry_run=dry, report=rep, **HILL)
    anchor = ANCHORS[name]
    pts = [(CENTRE[0] + dx, CENTRE[1] + dz) for dx in range(-72, 73, 4) for dz in range(-72, 73, 4)]
    pts = [p for p in pts if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= r + qr + 8.0 for q, qr in keep_clear)]
    pts.sort(key=lambda p: math.hypot(p[0] - anchor[0], p[1] - anchor[1]))
    tried = 0
    for p in pts:
        if not lawful(p):
            continue
        res = card_accept(draft, cmd(p), B9, name)
        tried += 1
        if res["ok"]:
            log(f"  {name} at {p} (r {r:.1f}): check {res['check_s']} s, accept {res['accept_s']} s")
            return p, r
        log(f"  {name} at {p} refused: {json.dumps(res.get('verdict') or {}, default=str)[:300]}")
        if tried >= 6:
            break
    raise SystemExit(f"no lawful spot passed for the {name}")


# ---------------------------------------------------------------- the real RecipeBar, offscreen, synchronous runner
class SyncRunner:
    def __init__(self):
        self.argvs = []

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        t0 = time.time()
        r = subprocess.run([str(a) for a in argv], cwd=cwd, capture_output=True, text=True, timeout=1800,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        log(f"    job {argv[5] if len(argv) > 5 else argv}: rc {r.returncode} in {time.time() - t0:.1f} s")
        done(r.returncode, r.stdout + r.stderr)

    def kill(self):
        pass

    def busy(self):
        return False

    def wait(self, msecs=0):
        return True


def make_bar(root):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    opened = []
    runner = SyncRunner()
    bar = RecipeBar(pick_palette("dark"), game_fn=lambda: GAME, source_fn=lambda: SOURCE, runner=runner,
                    drafts_root=root, ask=lambda t, x: True, on_edit=lambda row, label: opened.append((row, label)),
                    disc_fn=lambda: 9)
    return app, bar, runner, opened


def edit_island(root, new_cmd, tag):
    """The bar's Edit on step 1 (the island), the card's Accept of the edited island, then the bar's put-back."""
    app, bar, runner, opened = make_bar(root)
    d = bar.draft()
    before = world_files(d)
    bar.select(0)
    bar.edit()
    assert opened, bar.status_lbl.text()
    t0 = time.time()
    res = card_accept(d, new_cmd, ISLAND_BLANK, tag)
    if not res["ok"]:
        v = res.get("verdict") or {}
        job = res.get("check") or res.get("accept") or {}
        why = (v.get("refused") or {}).get("message") or f"the job wrote no verdict (rc {job.get('rc')}): " \
            + (job.get("err") or job.get("out") or "")[-300:]
        bar.cancel_edit("card refused")
        return {"refused_by": "card", "why": why, "restored": world_files(d) == before}
    n0 = len(runner.argvs)
    bar.edit_accepted()
    jobs = [a[5] for a in runner.argvs[n0:]]
    text = bar.status_lbl.text()
    after = world_files(d)
    out = {"text": text, "jobs": jobs, "took": round(time.time() - t0, 1), "verdict": res.get("verdict")}
    if text.startswith("Not edited"):
        out.update(refused_by="put-back", why=text, restored=after == before)
    else:
        out["changed_files"] = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    return out


def build():
    from ff9mapkit.world import draft as D
    work = guard(OUT / "build")
    if work.exists():
        shutil.rmtree(work)
    d = D.ensure_draft(SOURCE, game=GAME, root=work, disc=9)
    st = {}
    for seed in SEEDS:
        res = card_accept(d, island_cmd(seed), ISLAND_BLANK, "island")
        if res["ok"]:
            log(f"island drawn, seed {seed}: check {res['check_s']} s, accept {res['accept_s']} s")
            st["seed"] = seed
            break
    else:
        raise SystemExit("no seed passed")
    keep = []
    for name in ("mountain", "forest", "hill"):
        p, r = place_feature(name, d, keep)
        keep.append((p, r))
        st[name] = {"at": p, "r": r}
    h = D.history(d)
    st["labels"] = [s["label"] for s in h["steps"]]
    if ORIG.exists():
        shutil.rmtree(ORIG)
    shutil.copytree(work, ORIG)
    shutil.rmtree(work, ignore_errors=True)
    STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")
    log(f"recipe: {st['labels']}; ORIG kept at {ORIG}")
    return st


def plan_edits(st):
    """[(label, kind, edits)]: FAR edits round the coast clear of every relief footprint (by 12u past the stretch),
    then CONSUMING pulls toward each relief step."""
    from ff9mapkit.world import sketch as SK
    ring = SK.dress(SKETCH, seed=float(st["seed"]))
    feats = [(tuple(st[n]["at"]), st[n]["r"]) for n in ("mountain", "forest", "hill")]
    nrm = SK.outward_normals(ring)
    out = []
    n = len(ring)
    shapes = [(32.0, 4.0), (48.0, -5.0), (64.0, 8.0), (40.0, -8.0), (24.0, 3.0), (80.0, 6.0), (56.0, -4.0),
              (36.0, 10.0)]
    picks = 0
    for i in range(0, n, max(1, n // 32)):
        w, d = shapes[picks % len(shapes)]
        span = SK.edit_span(ring, i, w)
        reach = min(math.hypot(ring[k][0] - fx, ring[k][1] - fz) - fr for k in span for (fx, fz), fr in feats)
        if reach < 12.0 + abs(d):
            continue
        pt = (round(ring[i][0] + nrm[i][0], 1), round(ring[i][1] + nrm[i][1], 1))
        try:
            SK.coast_edit(ring, (*pt, w, d))
        except SK.CoastEditRefused:
            continue
        out.append((f"far{picks:02d} {w:g}/{d:+g} at {pt[0]:g},{pt[1]:g} ({reach:.0f}u clear)", "far",
                    [(*pt, w, d)]))
        picks += 1
    for name in ("mountain", "forest", "hill"):
        (fx, fz), fr = tuple(st[name]["at"]), st[name]["r"]
        i = min(range(n), key=lambda k: math.hypot(ring[k][0] - fx, ring[k][1] - fz))
        pt = (round(ring[i][0] + nrm[i][0], 1), round(ring[i][1] + nrm[i][1], 1))
        gap = math.hypot(ring[i][0] - fx, ring[i][1] - fz) - fr
        # one pull reaches 10u at most: pulls stacked in order (each on the coast the one before left, its point
        # that coast's own) until together they reach past the footprint's edge
        times = max(1, math.ceil((gap + 2.0) / 10.0))
        pulls, ring2 = [], ring
        for _t in range(times):
            j = min(range(n), key=lambda k: math.hypot(ring2[k][0] - fx, ring2[k][1] - fz))
            nn = SK.outward_normals(ring2)[j]
            p = (round(ring2[j][0] + nn[0], 1), round(ring2[j][1] + nn[1], 1))
            pulls.append((*p, 60.0, -10.0))
            try:
                ring2 = SK.coast_edit(ring2, pulls[-1])["ring"]
            except SK.CoastEditRefused:
                break
        out.append((f"take-{name} {len(pulls)}x60/-10 at {pt[0]:g},{pt[1]:g} (its footprint {gap:.0f}u in)",
                    "consume", pulls))
    two = [e for _l, k, e in out if k == "far"][:2]
    if len(two) == 2:
        out.append(("far two edits", "far", two[0] + two[1]))
    return out


def main(only=""):
    OUT.mkdir(parents=True, exist_ok=True)
    if only == "build" or not (ORIG / "FF9CustomMap-world.disc9.draft").is_dir() or not STATE.is_file():
        build()
        if only == "build":
            return
    st = json.loads(STATE.read_text(encoding="utf-8"))
    res = {}
    # one file per selection (and per C38_PUTBACK_TAG: the unpinned counterfactual runs from a broken kit copy)
    tag = "".join(f"-{t}" for t in (os.environ.get("C38_PUTBACK_TAG", ""), only) if t)
    result = guard(OUT / f"putback{tag}.json")
    work = guard(OUT / f"work{tag}")
    for label, kind, edits in plan_edits(st):
        if only and only not in label:
            continue
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(ORIG, work)
        log(f"\n== {label}: {edits}")
        r = edit_island(work, island_cmd(st["seed"], edits), label.split()[0] + tag)
        r["kind"] = kind
        r["edits"] = edits
        res[label] = r
        if "refused_by" in r:
            log(f"   REFUSED by the {r['refused_by']}: {r['why'][:300]} (the draft as it was: {r.get('restored')})")
        else:
            log(f"   {r['text']}\n   files changed {len(r['changed_files'])}; jobs {r['jobs']}; {r['took']} s")
        result.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    far = [r for r in res.values() if r["kind"] == "far"]
    con = [r for r in res.values() if r["kind"] == "consume"]
    summ = {"far": len(far), "far_put_back": sum(1 for r in far if "refused_by" not in r),
            "far_refused": [r.get("why", "")[:200] for r in far if "refused_by" in r],
            "consume": len(con), "consume_refused_in_words": sum(1 for r in con if "refused_by" in r),
            "consume_put_back": sum(1 for r in con if "refused_by" not in r),
            "replayed": sum(int(t.split("(")[1].split(" as they")[0]) for r in far if "refused_by" not in r
                            for t in [r["text"]] if "as they were" in t),
            "seed": st["seed"], "relief": {n: st[n] for n in ("mountain", "forest", "hill")}}
    log(json.dumps(summ, indent=1))
    result.write_text(json.dumps({"summary": summ, "cases": res}, indent=1, default=str), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return summ


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[a.index("--only") + 1] if "--only" in a else "")
