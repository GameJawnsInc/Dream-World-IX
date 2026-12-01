r"""THE KIT HOST PARITY BOARD -- the kit's ``ff9mapkit.sfxhost`` against this folder's calibrated study host.

    py studies\custom-summons\headless\kit_host_parity.py kp1 --jobs 6      # whole corpus, both hosts
    py studies\custom-summons\headless\kit_host_parity.py kp2              # rolls 1-3 vs raster.run
    py studies\custom-summons\headless\kit_host_parity.py kp3              # controls that must DIFFER
    py studies\custom-summons\headless\kit_host_parity.py kp1 --only 227,186

The kit host CARRIES this folder's ``sfx_host.py`` (studies/summon-viewing-export/PLAN.md, R1); this board
is what holds the two equal. Exit 0 = pass, 1 = a board failed, 2 = an input is missing. Outputs (derived
from stock containers) go only to ``C:\gd\SCRATCH\summon-format\headless\kit-parity\``.

KP1 -- every corpus container, roll 0, a player's SFXRework request, zero VRAM fill, played by BOTH hosts:
      the whole summary must be equal (outcome incl. the timeout class, stream sha256, H changes, creature
      window, prim frames, sampled cells, blit cells, uploads, events, callbacks, ...), timing aside. The
      same pass plays the kit host again with the VRAM starting at 0x00FF (Memoria's own fill) and lists
      which containers' results change -- the FILL CENSUS, a report, not a gate.
KP2 -- rolls 1-3 on ef227/186/179: the kit host's primitive stream at roll N must equal the stream the
      study's ``raster.run`` plays at roll N (``sfx_host.set_roll``; RasterHost starts VRAM at 0x00FF, so the
      kit plays with that fill too). Control: roll N against roll N+1 must differ on at least one effect.
KP3 -- controls through the kit host: the legacy request (flgs 0) on ef227 and an enemy caster on ef179
      must each change the stream, with every run ``ok``; if either does not, the comparison cannot tell
      requests apart. (ef227 itself is caster-invariant, so it cannot be the caster control.)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[2]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import sfx_host as H                                     # noqa: E402
import ff9mapkit                                         # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__
from ff9mapkit.sfxhost import child as KC, stage as KS   # noqa: E402

OUT = H.OUT_DIR / "kit-parity"
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
#: summary keys that are timing, provenance or kit-only additions, not playback
SKIP = {"seconds", "source", "returncode", "stderr_tail", "plugin_sha256", "rows", "roll", "seed_word", "vram_fill"}


def _kit_staged():
    # the kit's own staging, into a SCRATCH cache (the board never touches the user's default cache)
    return KS.stage(GAME, OUT / "plugin-cache")


def _diff(a: dict, b: dict) -> list:
    keys = (set(a) | set(b)) - SKIP
    return sorted(k for k in keys if a.get(k) != b.get(k))


def kp1(ids, jobs: int) -> int:
    st = _kit_staged()
    if st.sha256 not in H.PINNED_BUILDS:
        print("KP1: the staged plugin is not the study host's pinned build -- MISSING")
        return 2

    def one(e):
        blob = (H.CORPUS / ("ef%03d.bytes" % e)).read_bytes()
        s = H.run_effect(e)
        k = KC.run(blob, e, st)
        f = KC.run(blob, e, st, vram_fill=0x00FF)
        return e, _diff(s, k), s.get("outcome"), _diff(k, f)

    rows = {}
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        for i, (e, d, outcome, fill) in enumerate(ex.map(one, ids), 1):
            rows[e] = {"diff": d, "outcome": outcome, "fill_diff": fill}
            if d or i % 50 == 0:
                print("  [%3d/%d] ef%03d %s%s" % (i, len(ids), e, outcome, ("  DIFF " + ",".join(d)) if d else ""),
                      flush=True)
    bad = {e: r for e, r in rows.items() if r["diff"]}
    fill = {e: r["fill_diff"] for e, r in rows.items() if r["fill_diff"]}
    outcomes = {}
    for r in rows.values():
        outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "kp1.json").write_text(json.dumps({"containers": len(rows), "outcomes": outcomes,
                                              "mismatches": {"ef%03d" % e: r["diff"] for e, r in bad.items()},
                                              "fill_census": {"ef%03d" % e: d for e, d in sorted(fill.items())}},
                                             indent=1), encoding="utf-8")
    print("KP1 %d/%d equal (outcomes %s); fill census: %d container(s) change under 0x00FF -> %s"
          % (len(rows) - len(bad), len(rows), outcomes, len(fill), OUT / "kp1.json"))
    print("KP1", "PASS" if not bad and rows else "FAIL")
    return 0 if not bad and rows else 1


_RASTER_CHILD = r"""
import hashlib, json, struct, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import sfx_host as H, raster as R
ef, roll = int(sys.argv[2]), int(sys.argv[3])
blob = (H.CORPUS / ("ef%03d.bytes" % ef)).read_bytes()
bdir, _sha = H.resolve_bin(None)
r = R.run(bdir, blob, ef, frames=set(), keep_prims=True, roll=roll)
h = hashlib.sha256()
n = 0
for f in sorted(r["prim_log"]):
    for code, body, otz in r["prim_log"][f]:
        h.update(body); h.update(struct.pack("<i", otz)); n += 1
print("RASTERSHA " + json.dumps({"sha": h.hexdigest(), "prims": n, "frames": r["frames"]}))
"""


def _raster_stream(ef: int, roll: int) -> dict:
    cp = subprocess.run([sys.executable, "-I", "-c", _RASTER_CHILD, str(_HERE), str(ef), str(roll)],
                        capture_output=True, text=True, timeout=900)
    for line in cp.stdout.splitlines():
        if line.startswith("RASTERSHA "):
            return json.loads(line[len("RASTERSHA "):])
    raise RuntimeError("raster child failed: %s" % cp.stderr[-400:])


def kp2(efs=(227, 186, 179), rolls=(1, 2, 3)) -> int:
    st = _kit_staged()
    ok, shas = True, {}
    for ef in efs:
        path = H.CORPUS / ("ef%03d.bytes" % ef)
        if not path.exists():
            print("KP2 ef%03d: corpus file MISSING" % ef)
            return 2
        blob = path.read_bytes()
        for roll in rolls:
            k = KC.run(blob, ef, st, roll=roll, vram_fill=0x00FF)
            r = _raster_stream(ef, roll)
            same = k.get("stream_sha256") == r["sha"] and k.get("prims_total") == r["prims"]
            shas[(ef, roll)] = k.get("stream_sha256")
            ok &= same and k.get("outcome") == "ok"
            print("KP2 ef%03d roll %d  kit %s (%s prims, seed word %s)  raster.run %s (%s prims)  %s"
                  % (ef, roll, (k.get("stream_sha256") or "")[:16], k.get("prims_total"), k.get("seed_word"),
                     r["sha"][:16], r["prims"], "EQUAL" if same else "DIFFERENT"))
    moved = sum(1 for ef in efs for a, b in zip(rolls, rolls[1:]) if shas[(ef, a)] != shas[(ef, b)])
    print("KP2 control: %d (effect, consecutive roll) pairs differ (must be > 0)" % moved)
    ok &= moved > 0
    print("KP2", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def kp3() -> int:
    """Legacy request on ef227 (the channel burst draws from f5); enemy caster on ef179 (Leviathan runs two
    frames shorter as an enemy). ef227 itself plays the same stream for either caster -- it is one of the
    containers the caster does not move -- so it cannot be the caster control (measured when this board
    was written: ef186/211 also caster-invariant; ef038/179/251/261 not)."""
    st = _kit_staged()
    b227 = (H.CORPUS / "ef227.bytes").read_bytes()
    b179 = (H.CORPUS / "ef179.bytes").read_bytes()
    base, legacy = KC.run(b227, 227, st), KC.run(b227, 227, st, mode="legacy")
    p179, e179 = KC.run(b179, 179, st), KC.run(b179, 179, st, caster="enemy")
    runs = (base, legacy, p179, e179)
    oks = all(r.get("outcome") == "ok" and r.get("stream_sha256") for r in runs)   # a dead run is no control
    a = base.get("stream_sha256") != legacy.get("stream_sha256")
    b = p179.get("stream_sha256") != e179.get("stream_sha256")
    print("KP3 ef227 legacy request differs: %s (prim_frames %s -> %s)   ef179 enemy caster differs: %s "
          "(prim_frames %s -> %s)   outcomes %s" % (a, base.get("prim_frames"), legacy.get("prim_frames"), b,
                                                    p179.get("prim_frames"), e179.get("prim_frames"),
                                                    [r.get("outcome") for r in runs]))
    ok = oks and a and b
    print("KP3", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="board", required=True)
    p1 = sub.add_parser("kp1")
    p1.add_argument("--jobs", type=int, default=6)
    p1.add_argument("--only")
    sub.add_parser("kp2")
    sub.add_parser("kp3")
    a = ap.parse_args(argv)
    if a.board == "kp1":
        ids = [int(x) for x in a.only.split(",")] if a.only else H.corpus_ids()
        if not ids:
            print("KP1: no corpus at %s -- MISSING" % H.CORPUS)
            return 2
        return kp1(ids, a.jobs)
    if a.board == "kp2":
        return kp2()
    return kp3()


if __name__ == "__main__":
    sys.exit(main())
