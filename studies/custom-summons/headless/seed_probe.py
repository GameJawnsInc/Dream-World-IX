r"""THE SEED PROBE -- which of an effect's reads depend on the plugin's random state?

    py -I seed_probe.py calibrate --ef 72            # is the address the generator?  how many draws?
    py -I seed_probe.py sweep --ef 52,66,72 --seeds 8 [--draw] [--old-request]
    py -I seed_probe.py corpus --seeds 4 --jobs 6    # every container, prim level -> SCRATCH seed-probe/

WHY
---
An effect program draws its random numbers from ONE generator: the ANSI C ``rand()`` LCG, inlined, on a
shared state word in the plugin's data (tier-r ``CALLBACK-OPS.md``: ``seed = seed * 1103515245 + 12345``,
value ``seed >> 16``; HLE ops 48 / 49 / 50).  Nothing reseeds it between effects, so in a real battle an
effect starts from whatever the effects before it left.  A headless run starts from the word the DLL
loads with -- which is why the FIRST effect of a launch matches headless frame for frame and later
ones do not (``README.md``, *What is left of the difference*).

The censuses run every container ONCE, from that one starting word.  When the host began sending the
SFXRework request the program's own channel stopped running, and with it the draws the channel made --
so every effect now meets the generator at another phase.  A few reads moved that the channel never
made (a page read through another CLUT, a read present in one census and not the other).  This probe
asks the question that follows: is such a read a property of the EFFECT, or of the phase it met?

It sets the state word before ``SFX_Play`` and runs the container, once per seed, each in its own
process.  A read present under every seed is the effect's; one that comes and goes is a draw of the
dice, and a single-seed census can report it or miss it.

``calibrate`` is the check that the instrument can fail: the word must sit on the LCG orbit of its own
starting value after a run (the count of steps is the number of draws the effect made), an effect that
draws nothing must leave it untouched, and a different seed must change the primitive stream of an
effect that draws and leave unchanged the stream of one that does not.

Pinned build only (``sfx_host.PINNED_BUILDS``): the state word is addressed by RVA.  Reads SCRATCH and
the staged plugin; writes SCRATCH ``headless/seed-probe`` only.
"""
from __future__ import annotations

import argparse
import ctypes as C
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import sfx_host as H                                     # noqa: E402

OUT = H.OUT_DIR / "seed-probe"
#: the generator's state word and its constants live with the host (``sfx_host.SEED_RVA``): a census
#: run with ``--roll N`` and this probe's seed N are the same starting state
SEED_RVA = H.SEED_RVA
LCG_A, LCG_C = H.LCG_A, H.LCG_C
#: how far ``calibrate`` walks the orbit looking for the state a run left
MAX_DRAWS = 20_000_000


def seed_for(i: int, initial: int) -> int:
    """Seed ``i`` of a sweep: 0 is the word the DLL loads with (what every census ran from); the rest
    are spread over the 32-bit state space, the same values on every run."""
    return H.roll_seed(i, initial)


def draws_between(a: int, b: int, limit: int = MAX_DRAWS) -> int:
    """How many LCG steps take state ``a`` to ``b`` (-1 if not within ``limit``)."""
    s = a
    for n in range(limit + 1):
        if s == b:
            return n
        s = (s * LCG_A + LCG_C) & 0xFFFFFFFF
    return -1


# ============================================================== one run, in its own process
def child(ef: int, seed_index: int, out: str, draw: bool, caster: str, old_request: bool = False) -> int:
    bdir, sha = H.resolve_bin(None, None)
    if sha not in H.PINNED_BUILDS:
        raise SystemExit("the seed probe needs the pinned plugin build (the state word is an RVA)")
    blob, _source, _ = H.load_container(ef, None, False, None)
    state = {}
    real = H.request_for

    def request_for(mode="rework", who="player"):
        # called after SFX_InitBattle and before SFX_Play, in both runners: the place to set the phase
        base = C.windll.kernel32.GetModuleHandleW(H.PLUGIN)
        word = C.c_uint32.from_address((base or 0) + SEED_RVA) if base else None
        if word is None:
            raise SystemExit("the plugin is not loaded")
        state["initial"] = word.value
        word.value = seed_for(seed_index, word.value)
        state["seed"], state["word"] = word.value, word
        # ``--old-request``: the request the host sent before 2026-11-28 -- the SFXRework callback, but
        # ``flgs`` 0 and no start signal, so the program runs its own caster channel first
        return real("legacy" if old_request else mode, who)

    C.windll.kernel32.GetModuleHandleW.restype = C.c_void_p
    C.windll.kernel32.GetModuleHandleW.argtypes = [C.c_wchar_p]
    H.request_for = request_for
    doc = {"effect": ef, "seed_index": seed_index, "plugin_sha256": sha, "caster": caster, "draw": draw,
           "old_request": old_request}
    if draw:
        import raster as R
        res = R.run(bdir, blob, ef, frames=None, trace=True, caster=caster)
        reads = {}
        for where, by_cell in R.source_book(res["stats"]).items():
            for cell, ups in by_cell.items():
                for v in ups.values():
                    for clut in (v["cluts"] or {"": 0}):
                        reads.setdefault("%s %s %s" % (where, cell, clut), set()).update(v["frame_list"])
        doc.update(frames=res["frames"], faults=len(res["faults"]),
                   reads={k: [min(v), max(v), len(v)] for k, v in sorted(reads.items())})
    else:
        res = H.run_in_process(bdir, blob, ef, pin=H.PINNED_BUILDS[sha], caster=caster)
        reads = {}
        for cell, v in res["sampled_cells"].items():
            for clut in v["cluts"]:
                reads["prim %s x%s_y%s" % ((cell,) + tuple(clut.split(",")))] = list(v["frames"]) + [v["prims"]]
        doc.update(frames=res["frames"], stream_sha256=res["stream_sha256"],
                   prims_total=res["prims_total"], reads=dict(sorted(reads.items())),
                   blits=sorted(res.get("dr_move_dst_cells") or {}))
    after = state["word"].value
    doc.update(initial_state=state["initial"], seed=state["seed"], state_after=after,
               draws=draws_between(state["seed"], after))
    p = H._refuse_repo_path(Path(out))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return 0


def spawn(ef: int, seed_index: int, out: Path, draw: bool = False, caster: str = "player",
          timeout: float = 1800.0, old_request: bool = False) -> dict:
    cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--child", str(ef), str(seed_index), str(out),
           "--caster", caster] + (["--draw"] if draw else []) + (["--old-request"] if old_request else [])
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, cwd=str(_HERE), timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"effect": ef, "seed_index": seed_index, "error": "timeout"}
    if cp.returncode or not out.exists():
        return {"effect": ef, "seed_index": seed_index, "error": (cp.stdout + cp.stderr)[-400:]}
    return json.loads(out.read_text(encoding="utf-8"))


def unstable(runs: list) -> dict:
    """``{read: the seed indices that saw it}`` for every read that is not under every seed."""
    seen = {}
    for r in runs:
        for k in r.get("reads", {}):
            seen.setdefault(k, []).append(r["seed_index"])
    n = len(runs)
    return {k: v for k, v in sorted(seen.items()) if len(v) != n}


# ============================================================== the commands
def calibrate(a) -> int:
    out = H._refuse_repo_path(Path(a.out)) / "calibrate"
    ok = True
    for ef in [int(x) for x in a.ef.split(",")]:
        r0 = spawn(ef, 0, out / ("ef%03d.s0.json" % ef))
        r0b = spawn(ef, 0, out / ("ef%03d.s0b.json" % ef))
        r1 = spawn(ef, 1, out / ("ef%03d.s1.json" % ef))
        if any("error" in r for r in (r0, r0b, r1)):
            print("ef%03d: a run failed: %s" % (ef, [r.get("error") for r in (r0, r0b, r1)]))
            ok = False
            continue
        on_orbit = r0["draws"] >= 0 and r1["draws"] >= 0
        same_seed_same_stream = r0["stream_sha256"] == r0b["stream_sha256"]
        moved = r0["stream_sha256"] != r1["stream_sha256"]
        # an effect that draws no random number cannot be moved by the seed; one that draws must be
        # (a draw that changes no primitive is possible, so "draws but did not move" is reported, not failed)
        coherent = (not moved) if r0["draws"] == 0 else True
        print("ef%03d: state %08X -> %08X, %s draw(s); the other seed made %s; two runs of one seed: %s; "
              "the other seed's stream: %s"
              % (ef, r0["seed"], r0["state_after"], r0["draws"], r1["draws"],
                 "identical" if same_seed_same_stream else "DIFFER",
                 "differs" if moved else "identical"))
        ok = ok and on_orbit and same_seed_same_stream and coherent
    print("CALIBRATION %s" % ("HOLDS" if ok else "FAILS"))
    return 0 if ok else 1


def sweep(a) -> int:
    out = H._refuse_repo_path(Path(a.out)) / (("sweep-draw" if a.draw else "sweep")
                                              + ("-old-request" if a.old_request else ""))
    ids = [int(x) for x in a.ef.split(",")]
    jobs = [(e, i) for e in ids for i in range(a.seeds)]
    with ThreadPoolExecutor(a.jobs) as pool:
        got = list(pool.map(lambda j: spawn(j[0], j[1], out / ("ef%03d.s%d.json" % j), a.draw, a.caster,
                                            old_request=a.old_request), jobs))
    rc = 0
    for e in ids:
        runs = [r for r in got if r["effect"] == e]
        errs = [r for r in runs if "error" in r]
        if errs:
            print("ef%03d: %d run(s) failed: %s" % (e, len(errs), errs[0]["error"][-200:]))
            rc = 1
            continue
        un = unstable(runs)
        print("ef%03d: %d seed(s); frames %s; draws %s; %d read(s) under every seed, %d that come and go"
              % (e, len(runs), sorted({r["frames"] for r in runs}), [r["draws"] for r in runs],
                 len(set.intersection(*[set(r["reads"]) for r in runs])), len(un)))
        for k, v in un.items():
            spans = [r["reads"][k] for r in runs if k in r["reads"]]
            print("      %-44s seeds %s   %s" % (k, v, spans[0]))
    return rc


def corpus(a) -> int:
    out = H._refuse_repo_path(Path(a.out)) / "corpus"
    ids = [int(x) for x in a.only.split(",")] if a.only else H.corpus_ids()
    jobs = [(e, i) for e in ids for i in range(a.seeds)]
    with ThreadPoolExecutor(a.jobs) as pool:
        got = list(pool.map(lambda j: spawn(j[0], j[1], out / "runs" / ("ef%03d.s%d.json" % j), False,
                                            a.caster, 300.0), jobs))
    rows, errs = {}, []
    for e in ids:
        runs = [r for r in got if r["effect"] == e]
        if any("error" in r for r in runs):
            errs.append(e)
            continue
        un = unstable(runs)
        cells = {}
        for k, v in un.items():
            cells.setdefault(k.split(" ")[1], []).append(k.split(" ")[2])
        # a cell@depth that is itself not under every seed (not merely one of its CLUTs)
        per_seed_cells = [{k.split(" ")[1] for k in r["reads"]} for r in runs]
        cell_level = sorted(set.union(*per_seed_cells) - set.intersection(*per_seed_cells))
        blit_sets = {tuple(r["blits"]) for r in runs}
        rows["ef%03d" % e] = {"draws": [r["draws"] for r in runs], "frames": [r["frames"] for r in runs],
                              "streams": len({r["stream_sha256"] for r in runs}),
                              "unstable": un, "unstable_cells": cell_level,
                              "blit_cell_sets": len(blit_sets)}
    doc = {"containers": len(ids), "seeds": a.seeds, "caster": a.caster, "errors": errs, "rows": rows}
    (out / "corpus.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    drawing = [e for e, r in rows.items() if r["draws"][0] > 0]
    moved = [e for e, r in rows.items() if r["streams"] > 1]
    clut = [e for e, r in rows.items() if r["unstable"]]
    cell = [e for e, r in rows.items() if r["unstable_cells"]]
    length = [e for e, r in rows.items() if len(set(r["frames"])) > 1]
    blit = [e for e, r in rows.items() if r["blit_cell_sets"] > 1]
    print("seed probe, prim level: %d containers x %d seeds, %d error(s) -> %s" % (len(ids), a.seeds, len(errs), out))
    print("   draw at least one random number (seed 0): %d" % len(drawing))
    print("   primitive stream differs between seeds:    %d" % len(moved))
    print("   length differs between seeds:              %d  %s" % (len(length), length))
    print("   blit destination cells differ:             %d  %s" % (len(blit), blit))
    print("   a (cell, depth, CLUT) read comes and goes: %d" % len(clut))
    print("   ...of which a (cell, depth) itself does:   %d" % len(cell))
    for e in clut:
        r = rows[e]
        print("      %s  %s" % (e, "; ".join("%s seeds %s" % (k[5:], v) for k, v in r["unstable"].items())))
    return 1 if errs else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", nargs="?", choices=("calibrate", "sweep", "corpus"))
    ap.add_argument("--ef", help="comma-separated effect ids")
    ap.add_argument("--only", help="corpus: comma-separated effect ids (default: every container)")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--draw", action="store_true",
                    help="sweep: render every frame with the source tracker (fragment reads, slow) "
                         "instead of reading the primitive stream")
    ap.add_argument("--caster", choices=sorted(H.CASTERS), default="player")
    ap.add_argument("--old-request", action="store_true",
                    help="sweep: send the request the host sent before the fix (flgs 0, no start signal), "
                         "so the program's own channel runs -- is a read the channel's, or the dice's?")
    ap.add_argument("--out", default=str(OUT), help="output folder (SCRATCH only)")
    ap.add_argument("--child", nargs=3, metavar=("EF", "SEED", "OUT"), help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.child:
        return child(int(a.child[0]), int(a.child[1]), a.child[2], a.draw, a.caster, a.old_request)
    if a.cmd == "calibrate" and a.ef:
        return calibrate(a)
    if a.cmd == "sweep" and a.ef:
        return sweep(a)
    if a.cmd == "corpus":
        return corpus(a)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
