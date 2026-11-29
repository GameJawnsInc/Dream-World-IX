"""TIER W -- score a cast battery's probe log against the headless host and the kit's draw census.

One effect per process (the plugin is deterministic only from a fresh one); `--all` spawns a child per
effect found in the log.  For each in-game cast of the effect it answers three questions, none of which
needs an edit or an eye:

  ALIGNMENT   at which frame offset does the game's primitive stream equal the headless host's, and on how
              many frames?  (`raster.calibrate`'s RX1, scanned over offsets instead of taken at one.)  At
              that offset, does the renderer port reproduce the game's command buffer (RX2)?  The command
              buffer is scored where the primitives match in sequence AND depth (`raster.input_match`).
  KEYS        is the set of texture keys the game drew the set the headless run drew?  A key is a page, a
              depth and a CLUT, so equal sets mean no draw in the game read a page another way.
  CENSUS      for every row of the kit's draw census (`summons/draw_census.py`: page cell, depth, CLUT), did
              a draw in the game read that cell at that depth through that CLUT?  And the other way: is
              there a textured draw in the game the census has no row for?

    py cast_battery_score.py --log <sfxmeshprobe.log> --ef 227 [--caster player|enemy|auto]
    py cast_battery_score.py --log <sfxmeshprobe.log> --all --out C:\\gd\\SCRATCH\\summon-format\\headless\\cast-battery\\<run>

WHO CAST IT.  The log does not say, and it matters: an enemy's effect waits on the engine's start signal and
runs on its own timeline (`sfx_host.CASTERS`).  `--caster auto` (the default) scores the effect as a player's
cast, and when a cast does not align at offset 0 scores it again as an enemy's in a second process and
keeps, cast by cast, whichever aligns better.  The caster kept is in the JSON and the table.

WHAT THE LOG CAN AND CANNOT SAY.  A UVR row is one mesh key's u,v BOUND on one frame, and a mesh key is a whole
page and CLUT.  So a census row is CONFIRMED when a mesh at its depth and CLUT has a bound that touches its cell,
PAGE-ONLY when such a mesh was drawn but its bound never reached that cell (the real battle's camera is not the
headless stage's, and a bound is not a fragment), and ABSENT when the game drew no mesh at that depth and CLUT
on that page at all.  The page and depth are read from the KEY (`raster.py`: tx = key>>16 & 15, ty = key>>20 & 1,
tp = key>>21 & 3, CLUT in the low 15 bits), so SPRT rows, which log no tpage of their own, are attributed too;
the decode is checked against the logged tpage on every row that has one, and printed.

Everything written is counts, frame numbers, keys and cell coordinates -- derived from stock containers, so the
JSON goes under SCRATCH and the path is refused inside the repository.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "ff9mapkit"))
sys.path.insert(0, str(HERE.parent / "headless"))
sys.path.insert(0, str(HERE))

HAS_TEXTURE = 0x8000
#: tp -> (bits per texel, texels per VRAM halfword, 64-px columns one page word spans)
DEPTHS = {0: (4, 4, 1), 1: (8, 2, 2), 2: (15, 1, 4)}
OFFSETS = range(-6, 46)
#: the draw census's surface: the scenery page cells (the creature's parts and the framebuffer lie outside it)
SURFACE_X, SURFACE_Y = 384, 256


def decode_key(key: int) -> dict:
    """Page, depth and CLUT of a texture key, as `raster.py`'s port of SFXKey reads them."""
    return {"tx": (key >> 16) & 0xF, "ty": (key >> 20) & 1, "tp": (key >> 21) & 3,
            "clut": ((key & 0x3F) * 16, (key >> 6) & 0x1FF)}


def cell_of(x: int, y: int) -> tuple[int, int]:
    return (x // 64) * 64, (y // 128) * 128


def bound_cells(k: dict, u0: int, u1: int, v0: int, v1: int) -> set:
    """The 64x128 VRAM cells a u,v bound reaches on the key's page."""
    per = DEPTHS[k["tp"]][1]
    x0, x1 = k["tx"] * 64 + u0 // per, k["tx"] * 64 + u1 // per
    y0, y1 = k["ty"] * 256 + v0, k["ty"] * 256 + v1
    return {(cx, cy) for cx in range((x0 // 64) * 64, x1 + 1, 64) for cy in range((y0 // 128) * 128, y1 + 1, 128)}


def page_cells(k: dict) -> set:
    cols = DEPTHS[k["tp"]][2]
    return {(k["tx"] * 64 + 64 * c, k["ty"] * 256 + dy) for c in range(cols) for dy in (0, 128)}


# ---------------------------------------------------------------- the log
def uvr_casts(log: Path, effect: int) -> list[list[dict]]:
    import channel_d_verdict as CV
    return [c for c in CV.read_casts(log, effect)]


def effects_in(log: Path) -> Counter:
    """Every effect the log holds rows for.  PRIM rows count: a pre-recorded effect logs nothing else."""
    n: Counter = Counter()
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith(("MESH,", "PRIM,")):
                n[int(line.split(",", 2)[1])] += 1
    return n


# ---------------------------------------------------------------- alignment + keys (needs the plugin)
def _seq(prims, states) -> tuple:
    return tuple(sorted([(i, c) for i, c, *_ in prims] + [(s[0], s[1]) for s in states]))


def align(cast: dict, prim_log: dict, cmds: dict) -> dict:
    import raster as R
    g_seq = {f: _seq(row["prims"], row["states"]) for f, row in cast.items()}
    h_seq = {}
    for f, hp in prim_log.items():
        pr, st = R._headless_prim_rows(hp)
        h_seq[f] = tuple(sorted([(i, c) for i, c, *_ in pr] + st))
    scan = {o: sum(1 for f, s in g_seq.items() if h_seq.get(f + o) == s) for o in OFFSETS}
    ranked = sorted(scan.items(), key=lambda kv: (-kv[1], abs(kv[0])))
    best = ranked[0][0]
    rx2 = Counter()
    first_miss = None
    depth_matched = 0
    for f in sorted(cast):
        # the command buffer is judged where both sides fed the renderer the same primitives: same row
        # sequence AND same depths (two particles of one code at other depths trade places unseen)
        same, depth = R.input_match(cast[f], prim_log[f + best]) if (f + best) in prim_log else (False, False)
        depth_matched += int(depth and bool(cast[f]["prims"]))
        gm = [(i, k, t) for i, k, t in cast[f]["meshes"]]
        if not gm:
            continue
        hm = cmds.get(f + best, [])
        bucket = "match" if gm == hm else "differ"
        if not depth:
            rx2[("depths_differ_" if same else "unscored_") + bucket] += 1
            continue
        rx2[bucket] += 1
        if bucket == "differ" and first_miss is None:
            first_miss = {"frame": f, "ingame": gm[:6], "headless": hm[:6]}
    with_prims = sum(1 for f in cast if cast[f]["prims"])
    return {"offset": best, "matched_frames": ranked[0][1], "depth_matched_frames": depth_matched,
            "frames_with_prims": with_prims,
            "runner_up": {"offset": ranked[1][0], "matched_frames": ranked[1][1]},
            "scan_top": [{"offset": o, "matched_frames": n} for o, n in ranked[:4]],
            "rx2": dict(rx2), "rx2_first_miss": first_miss}


def keys(cast: dict, cmds: dict, offset: int) -> dict:
    g: dict = defaultdict(list)
    for f, row in cast.items():
        for _i, k, _t in row["meshes"]:
            g[k].append(f)
    h: dict = defaultdict(list)
    for f, rows in cmds.items():
        for _i, k, _t in rows:
            h[k].append(f)
    lo, hi = min(cast) + offset, max(cast) + offset
    span = lambda fs: [min(fs), max(fs), len(set(fs))]                       # noqa: E731
    tex = lambda k: bool(int(k, 16) & HAS_TEXTURE)                           # noqa: E731
    h_only = {k: span(v) for k, v in h.items() if k not in g}
    return {"both": len(set(g) & set(h)), "ingame": len(g), "headless": len(h),
            "ingame_only": {k: span(v) + ["textured" if tex(k) else "flat"] for k, v in g.items() if k not in h},
            # a headless-only key is the opening's (or the tail's) when no in-game frame covers its frames
            "headless_only": {k: v + ["textured" if tex(k) else "flat",
                                      "outside the cast's frames" if (v[1] < lo or v[0] > hi) else "inside"]
                              for k, v in h_only.items()}}


# ---------------------------------------------------------------- the census (kit table only)
def census(effect: int, rows: list[dict]) -> dict:
    from ff9mapkit.summons import draw_census as DC
    from ff9mapkit.summons import render_target as RT
    agree = total = 0
    touch: dict = defaultdict(set)          # (bpp, clut or None, cell) -> frames
    drawn: dict = defaultdict(set)          # (bpp, clut or None, cell of the key's page) -> frames
    groups: dict = defaultdict(lambda: {"frames": set(), "cells": set(), "keys": set()})
    for r in rows:
        key = int(r["key"], 16)
        k = decode_key(key)
        if k["tp"] not in DEPTHS:
            continue
        if r["tpage"] >= 0:
            total += 1
            agree += int((r["tpage"] & 15, (r["tpage"] >> 4) & 1, (r["tpage"] >> 7) & 3, r["clut"] & 0x7FFF)
                         == (k["tx"], k["ty"], k["tp"], key & 0x7FFF))
        bpp = DEPTHS[k["tp"]][0]
        clut = None if bpp == 15 else k["clut"]
        cells = bound_cells(k, r["u0"], r["u1"], r["v0"], r["v1"])
        for c in cells:
            touch[(bpp, clut, c)].add(r["frame"])
        for c in page_cells(k):
            drawn[(bpp, clut, c)].add(r["frame"])
        gr = groups[(bpp, clut, k["tx"], k["ty"])]
        gr["frames"].add(r["frame"])
        gr["cells"] |= cells
        gr["keys"].add(r["key"])

    out_rows = []
    tally: Counter = Counter()
    reads = DC.READS.get(int(effect), ())
    want = set()
    for rd in reads:
        cluts = [None] if rd.bpp == 15 or not rd.cluts else [c for c, _n in rd.cluts]
        for clut in cluts:
            want.add((rd.bpp, clut, rd.cell))
            k3 = (rd.bpp, clut, tuple(rd.cell))
            if touch.get(k3):
                verdict, frames = "confirmed", len(touch[k3])
            elif drawn.get(k3):
                verdict, frames = "page-only", len(drawn[k3])
            else:
                verdict, frames = "absent", 0
            tally[verdict] += 1
            out_rows.append({"cell": list(rd.cell), "bpp": rd.bpp, "clut": list(clut) if clut else None,
                             "verdict": verdict, "ingame_frames": frames,
                             "census_frames": [rd.screen_frames, rd.target_frames],
                             "census_shown": rd.shown, "census_target": rd.target})
    unexplained, off_surface, routed = [], [], []
    for (bpp, clut, tx, ty), gr in sorted(groups.items(), key=lambda kv: str(kv[0])):
        if any((bpp, clut, c) in want for c in gr["cells"]):
            continue
        row = {"bpp": bpp, "clut": list(clut) if clut else None, "page": [tx * 64, ty * 256],
               "cells": sorted(list(c) for c in gr["cells"]), "frames": len(gr["frames"]), "keys": sorted(gr["keys"])}
        # THE CENSUS'S SURFACE is the scenery page cells, x >= 384 and y >= 256.  Left of 384 are the creature's
        # parts (and, above y 256, the framebuffer the blur texture is read from): not rows it could have.
        on = [c for c in gr["cells"] if c[0] >= SURFACE_X and c[1] >= SURFACE_Y]
        if on and bpp == 15:
            # a 15bpp read samples no upload's bytes once the cast has a render target, so the draw census has
            # no row to give it: the ROUTES census is the table that names where that page's key reads from
            route = [r for r in RT.ROUTES.get(int(effect), ()) if tuple(r.page) == (tx * 64, ty * 256)]
            if route:
                row["route"] = sorted({r.kind for r in route})
                routed.append(row)
                continue
        (unexplained if on else off_surface).append(row)
    return {"censused": DC.censused(effect), "key_decode": [agree, total], "rows": len(out_rows),
            "tally": dict(tally), "detail": out_rows, "ingame_groups": len(groups), "unexplained": unexplained,
            "off_surface": off_surface, "routed_15bpp": routed}


# ---------------------------------------------------------------- one effect
def score(log: Path, effect: int, container: str | None, caster: str = "player") -> dict:
    import raster as R
    import sfx_host as H
    casts = [c for c in R.read_probe_log(log, effect) if c]
    uvr = uvr_casts(log, effect)
    blob, source, _ = H.load_container(effect, container, False, None)
    bdir, _sha = H.resolve_bin(None, None)
    cmds: dict = {}

    def keep(f, screen, cs, stats):
        cmds[f] = [(i, "%08X" % c.mesh.key, len(c.mesh.tris)) for i, c in enumerate(cs) if c.kind == "mesh"]

    res = R.run(bdir, blob, effect, frames=set(), max_frames=8000, on_frame=keep, keep_prims=True, caster=caster)
    drawn = sorted(f for f, hp in res["prim_log"].items() if hp)
    doc = {"effect": effect, "log": str(log), "container": source, "headless_frames": res["frames"], "casts": []}
    for i, cast in enumerate(casts):
        fs = sorted(cast)
        rep = {"cast": i, "frames": [fs[0], fs[-1], len(fs)], "caster": caster,
               "headless_drawn": [drawn[0], drawn[-1], len(drawn)] if drawn else None}
        rep["align"] = align(cast, res["prim_log"], cmds)
        # MESH and UVR rows are written by SFXDataMesh.Runtime.Render, the LIVE path (`LoadSFX ... UseCamera=True`).
        # An effect its sequence loads without the camera is PRE-RECORDED (LoadSFXRawLoop): the probe sees its
        # primitives and never its meshes, so there is nothing to judge keys or the census with -- say so
        # rather than score an empty set as "every row absent".
        rep["meshes_logged"] = any(row["meshes"] for row in cast.values())
        if rep["meshes_logged"]:
            rep["keys"] = keys(cast, cmds, rep["align"]["offset"])
            rep["census"] = census(effect, uvr[i] if i < len(uvr) else [])
        doc["casts"].append(rep)
    return doc


def say(doc: dict) -> None:
    for c in doc["casts"]:
        a = c["align"]
        rx2 = a["rx2"]
        hd = c.get("headless_drawn")
        print("ef%03d cast %d: frames %d-%d (%d), headless %d frames%s, scored as %s cast"
              % (doc["effect"], c["cast"] + 1, *c["frames"], doc["headless_frames"],
                 "" if not hd else " (drawing %d-%d)" % (hd[0], hd[1]),
                 "an enemy's" if c.get("caster") == "enemy" else "a player's"))
        if not c.get("meshes_logged", True):
            print("  ALIGN   offset %+d: %d of %d frames with primitives match the headless stream exactly "
                  "(next best %+d: %d)"
                  % (a["offset"], a["matched_frames"], a["frames_with_prims"], a["runner_up"]["offset"],
                     a["runner_up"]["matched_frames"]))
            print("  NO MESH ROWS: a pre-recorded effect (its sequence loads it without the camera); the probe "
                  "logs meshes on the live path only, so keys and the census are not judged")
            continue
        k, cz = c["keys"], c["census"]
        print("  ALIGN   offset %+d: %d of %d frames with primitives match the headless stream exactly "
              "(next best %+d: %d), %d in depth too; command buffer %d of %d scored%s%s"
              % (a["offset"], a["matched_frames"], a["frames_with_prims"], a["runner_up"]["offset"],
                 a["runner_up"]["matched_frames"], a.get("depth_matched_frames", 0), rx2.get("match", 0),
                 rx2.get("match", 0) + rx2.get("differ", 0),
                 "" if not a["rx2_first_miss"] else ", first miss f%d" % a["rx2_first_miss"]["frame"],
                 "" if not rx2.get("depths_differ_differ") else
                 " (+%d same-sequence frame(s) at other depths differ)" % rx2["depths_differ_differ"]))
        print("  KEYS    %d in game, %d headless, %d shared; in-game only %d; headless only %d (%d inside the "
              "cast's frames)"
              % (k["ingame"], k["headless"], k["both"], len(k["ingame_only"]), len(k["headless_only"]),
                 sum(1 for v in k["headless_only"].values() if v[-1] == "inside")))
        t = cz["tally"]
        print("  CENSUS  %d rows: %d confirmed, %d page-only, %d absent; in-game textured groups %d: %d on the "
              "scenery surface with no census row, %d 15bpp the routes census names (%s), %d off the surface "
              "(creature parts, framebuffer); key decode %d/%d"
              % (cz["rows"], t.get("confirmed", 0), t.get("page-only", 0), t.get("absent", 0), cz["ingame_groups"],
                 len(cz["unexplained"]), len(cz["routed_15bpp"]),
                 ", ".join(sorted({k for r in cz["routed_15bpp"] for k in r["route"]})) or "none",
                 len(cz["off_surface"]), *cz["key_decode"]))
        for r in cz["detail"]:
            if r["verdict"] != "confirmed":
                print("          %-9s cell %s %dbpp clut %s (census frames screen %d / target %d)"
                      % (r["verdict"], tuple(r["cell"]), r["bpp"], r["clut"], *r["census_frames"]))
        for u in cz["unexplained"]:
            print("          NO ROW    %dbpp clut %s page %s cells %s on %d frames, keys %s"
                  % (u["bpp"], u["clut"], tuple(u["page"]), u["cells"], u["frames"], u["keys"]))


def table(dirs: list[str]) -> int:
    """One markdown row per scored cast in ``dirs`` (each a folder of efNNN.json): counts only."""
    print("| effect | scored from | cast frames | headless draws | offset | frames matched | in depth too "
          "| command buffer | keys in game / shared / in-game only / headless only | census rows confirmed "
          "| page-only | absent | no census row |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tot: Counter = Counter()
    for d in dirs:
        for f in sorted(Path(d).glob("ef*.json")):
            doc = json.loads(f.read_text(encoding="utf-8"))
            for c in doc["casts"]:
                a = c["align"]
                who = "ef%03d%s" % (doc["effect"], " (enemy)" if c.get("caster") == "enemy" else "")
                hd = c.get("headless_drawn") or [0, 0]
                tot["frames"] += a["frames_with_prims"]
                tot["seq"] += a["matched_frames"]
                tot["depth"] += a.get("depth_matched_frames", 0)
                tot["offset0" if a["offset"] == 0 else "offset_other"] += 1
                tot["same_span" if (hd[0], hd[1]) == (c["frames"][0] + a["offset"], c["frames"][1] + a["offset"])
                    else "other_span"] += 1
                if not c.get("meshes_logged", True):
                    print("| %s | %s | %d-%d | %d-%d | %+d | %d of %d | %d | pre-recorded: no mesh rows | - | - | - "
                          "| - | - |"
                          % (who, Path(d).name, c["frames"][0], c["frames"][1], hd[0], hd[1], a["offset"],
                             a["matched_frames"], a["frames_with_prims"], a.get("depth_matched_frames", 0)))
                    tot["prerecorded"] += 1
                    continue
                k, cz = c["keys"], c["census"]
                t = cz["tally"]
                rx = a["rx2"]
                print("| %s | %s | %d-%d | %d-%d | %+d | %d of %d | %d | %d of %d | %d / %d / %d / %d | %d of %d "
                      "| %d | %d | %d |"
                      % (who, Path(d).name, c["frames"][0], c["frames"][1], hd[0], hd[1], a["offset"],
                         a["matched_frames"], a["frames_with_prims"], a.get("depth_matched_frames", 0),
                         rx.get("match", 0), rx.get("match", 0) + rx.get("differ", 0),
                         k["ingame"], k["both"], len(k["ingame_only"]), len(k["headless_only"]),
                         t.get("confirmed", 0), cz["rows"],
                         t.get("page-only", 0), t.get("absent", 0), len(cz["unexplained"])))
                tot["headless_only"] += len(k["headless_only"])
                tot["loose_differ"] += rx.get("depths_differ_differ", 0)
                tot["casts"] += 1
                tot["rows"] += cz["rows"]
                for v in ("confirmed", "page-only", "absent"):
                    tot[v] += t.get(v, 0)
                tot["unexplained"] += len(cz["unexplained"])
                tot["ingame_only"] += len(k["ingame_only"])
                tot["rx2"] += rx.get("match", 0)
                tot["rx2_n"] += rx.get("match", 0) + rx.get("differ", 0)
    print()
    print("%d live casts (+%d pre-recorded, aligned only): census %d of %d rows confirmed (%d page-only, %d absent); "
          "%d in-game textured group(s) with no census row; %d in-game-only key(s), %d headless-only; command "
          "buffer %d of %d scored frames (+%d same-sequence frame(s) at other depths that differ)"
          % (tot["casts"], tot["prerecorded"], tot["confirmed"], tot["rows"], tot["page-only"], tot["absent"],
             tot["unexplained"], tot["ingame_only"], tot["headless_only"], tot["rx2"], tot["rx2_n"],
             tot["loose_differ"]))
    print("offset 0 on %d of %d casts; headless draws exactly the cast's frames on %d; %d of %d frames match in "
          "sequence, %d in depth too"
          % (tot["offset0"], tot["offset0"] + tot["offset_other"], tot["same_span"], tot["seq"], tot["frames"],
             tot["depth"]))
    return 0


JSON_TAG = "CBSJSON "


def _score_child(log: Path, effect: int, container: str | None, caster: str) -> dict | None:
    """``score`` in a second process (the plugin is deterministic only from a fresh one)."""
    cmd = [sys.executable, str(Path(__file__).resolve()), "--log", str(log), "--ef", str(effect), "--caster", caster,
           "--json-stdout"]
    if container:
        cmd += ["--container", container]
    cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in cp.stdout.splitlines():
        if line.startswith(JSON_TAG):
            return json.loads(line[len(JSON_TAG):])
    return None


def _alignment(c: dict) -> tuple:
    a = c["align"]
    return (a["offset"] == 0, a["matched_frames"])


def keep_better(doc: dict, other: dict | None) -> dict:
    """Cast by cast, the scoring whose caster aligns better: offset 0 first, then more matched frames."""
    if other is None:
        return doc
    doc["casts"] = [b if _alignment(b) > _alignment(a) else a for a, b in zip(doc["casts"], other["casts"])]
    return doc


def main(argv=None) -> int:
    if argv is None and len(sys.argv) > 1 and sys.argv[1] == "--table":
        return table(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", required=True)
    ap.add_argument("--ef", type=int)
    ap.add_argument("--all", action="store_true", help="every effect in the log that has a stock container")
    ap.add_argument("--container", help="score against this container instead of the stock one")
    ap.add_argument("--caster", choices=("auto", "player", "enemy"), default="auto",
                    help="who cast it (the log does not say); auto = a player, re-scored as an enemy's where a "
                         "cast does not align at offset 0")
    ap.add_argument("--json-stdout", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out", help="a SCRATCH folder for efNNN.json")
    a = ap.parse_args(argv)
    log = Path(a.log)
    import sfx_host as H
    out = H._refuse_repo_path(Path(a.out)) if a.out else None
    if a.all:
        rc = 0
        for ef, n in sorted(effects_in(log).items()):
            if not (H.CORPUS / ("ef%03d.bytes" % ef)).exists():
                print("ef%03d: %d rows, no stock container in the corpus -- skipped" % (ef, n))
                continue
            cmd = [sys.executable, str(Path(__file__).resolve()), "--log", str(log), "--ef", str(ef),
                   "--caster", a.caster]
            if a.container:
                cmd += ["--container", a.container]
            if out:
                cmd += ["--out", str(out)]
            cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(cp.stdout.rstrip())
            if cp.returncode:
                rc = 1
                print("ef%03d: scoring failed: %s" % (ef, cp.stderr.strip()[-400:]))
        return rc
    if a.ef is None:
        ap.error("--ef or --all")
    doc = score(log, a.ef, a.container, "player" if a.caster == "auto" else a.caster)
    if a.json_stdout:
        print(JSON_TAG + json.dumps(doc))
        return 0
    if a.caster == "auto" and any(c["align"]["offset"] != 0 or not c["align"]["matched_frames"]
                                  for c in doc["casts"]):
        doc = keep_better(doc, _score_child(log, a.ef, a.container, "enemy"))
    say(doc)
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / ("ef%03d.json" % a.ef)).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
