r"""THE KIT RETIME, RUN: a retimed phase played on the game's own effect engine, stock beside retimed.

    py studies/custom-summons/tier-w/retime_kit_headless.py                 # every candidate phase
    py studies/custom-summons/tier-w/retime_kit_headless.py --only 227:c0:2 # one phase
    py studies/custom-summons/tier-w/retime_kit_headless.py --ticks 12      # another length

The kit's own self-check re-derives both clocks from the patched BYTES.  This board does the other
thing: it hands the patched container to the native effect engine (the headless host,
``studies/custom-summons/headless/sfx_host.py``) and reads what the engine DID on every frame, for
the stock container, the retimed one, and the retimed one with the program edit left out.

THE QUESTION IT ASKS.  A clean retime changes ONE thing: the phase is N ticks longer.  So the
retimed run must equal the stock run frame for frame until the phase begins, and equal the stock run
N frames later from the phase's end to the end of the effect -- on every column the host records:
the projection distance, the summon slot and its bones, the creature's root, the native view matrix
and how many primitives the frame emitted.

THE DICE ARE PINNED.  An effect program draws its random numbers from one generator, and a longer
phase draws more of them, so every later particle would differ for a reason that is not a retime
defect.  Each run here therefore resets the generator's state word before every frame: a frame's
draws depend only on what the program does in that frame.  (The word's address is the headless
host's ``SEED_RVA``, and ``seed_probe.py calibrate`` is its check.)

Per phase, at +N ticks:

* **H1  the stock and the retimed container play to their own end** (no assert, crash or
  timeout).  The third run, the retimed container with the program edit left out, is the falsifier:
  if the engine cannot even finish it, that is reported and counted for H6;
* **H2  the retimed cinematic is exactly N frames longer**;
* **H3  nothing before the phase changed**: the first frame that differs from stock is not the
  first frame of the effect;
* **H4  after the phase it is the stock cinematic, N frames later**: from some stock frame E on,
  the retimed run's frame f+N equals the stock run's frame f on every column, and the frames
  between the first difference and E are no more than the phase itself (plus the lock window);
* **H5  every camera install after the cut moved by N and none before it moved** (the frames on
  which the projection distance changes -- the number an in-game probe logs);
* **H6  the check can fail**: with the program edit left out, H4 does not hold where it held
  with it (reported, and gated only at a clean length);
* **H7  the kit's engine record says what this run says.**

A run that fails H4 is NOT a clean retime, whatever the kit's byte-level gates say.  Two things do
it, and both were found here, not predicted:

* something the phase leaves running reaches past its end.  ``ef227:c0`` state 2 passes every
  byte-level gate and fails H4 at every length: the creature keeps moving for the added ticks and
  stays 384 units a tick off its path for the 96 frames until the next program takes over;
* a cycle is left out of step.  Bahamut's entrance is clean at +12, +24 and +48 and not at +7; Ark's
  phase is clean at +24 and +48 and not at +12.  Clean is a property of a LENGTH.

So the kit carries what this board measures (``retime.ENGINE_RECORD``, per phase and per length)
and refuses a length without a clean row unless the spec acknowledges it.  H4 failing on a length
the record calls NOT CLEAN is this board passing: H7 is the gate.  With no ``--ticks`` each phase is
run at every length its record lists.

WHAT THIS DOES NOT COVER.  The host runs the native layer only: there is no text ``Sequence.seq`` in
it, so the outer text clock (sounds, fades, the damage cue) is not exercised, and nothing here is a
picture.  A cast is still the proof of what it looks like.

Needs the staged plugin (``py -I studies/custom-summons/headless/sfx_host.py stage``, the pinned
build), the corpus and the install.  Writes the built containers and the per-frame tables under
``C:\gd\SCRATCH\summon-format\retime-kit\``; nothing is deployed.
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_STUDY = os.path.dirname(_HERE)
_REPO = os.path.dirname(os.path.dirname(_STUDY))

#: the generator state every frame starts from in a pinned run (any constant; 0 rolls low first)
PINNED_SEED = 0x2545F491


def _pinned_child(argjson: str) -> int:
    """THE CHILD: play one container with the dice pinned.  Runs under ``py -I``, stdlib only.

    ``sfx_host.run_in_process`` loads the plugin with ``ctypes.CDLL`` and steps it with
    ``SFX_Update``.  This swaps in a ``CDLL`` whose ``SFX_Update`` first writes the generator's
    state word, and then lets the host run exactly as it always does."""
    import ctypes as C
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "sfx_host", os.path.join(_STUDY, "headless", "sfx_host.py"))
    host = importlib.util.module_from_spec(spec)
    sys.modules["sfx_host"] = host
    spec.loader.exec_module(host)

    class _Step:
        def __init__(self, fn, word):
            object.__setattr__(self, "_fn", fn)
            object.__setattr__(self, "_word", word)

        def __setattr__(self, k, v):
            setattr(self._fn, k, v)

        def __getattr__(self, k):
            return getattr(self._fn, k)

        def __call__(self, *a):
            self._word.value = PINNED_SEED
            return self._fn(*a)

    class _PinnedDll(C.CDLL):
        def __getattr__(self, name):
            fn = super().__getattr__(name)
            if name == "SFX_Update":
                fn = _Step(fn, C.c_uint32.from_address(self._handle + host.SEED_RVA))
                self.__dict__[name] = fn
            return fn

    C.CDLL = _PinnedDll
    return host._child_main(argjson)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "_pinned_child":
    raise SystemExit(_pinned_child(sys.argv[2]))

import argparse                                               # noqa: E402
import csv                                                    # noqa: E402
import json                                                   # noqa: E402
import subprocess                                             # noqa: E402
from pathlib import Path                                      # noqa: E402

for _p in (os.path.join(_REPO, "ff9mapkit"), os.path.join(_STUDY, "headless")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ff9mapkit                                              # noqa: E402

assert os.path.normcase(os.path.abspath(ff9mapkit.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), ff9mapkit.__file__

import sfx_host as H                                          # noqa: E402
from ff9mapkit import config                                  # noqa: E402
from ff9mapkit.summons import retime as RT                    # noqa: E402

CORPUS = os.environ.get("FF9_SUMMON_SCRATCH", r"C:\gd\SCRATCH\summon-format")
OUT = Path(CORPUS) / "retime-kit"

#: the phases that pass every BYTE-level check (``retime_corpus_check.py`` with every
#: acknowledgement granted).  Listed, not discovered, so a phase that stops building shows up here
#: as a refusal instead of silently leaving the board.
PHASES = ((227, "c0", 0), (227, "c0", 2), (381, "c3", 4))

#: every column the host records about a frame.  ``root`` is the creature's root translation WHERE
#: IT IS A POSE: the host's own creature test (an active slot, bones, and a translation under its
#: sanity bound).  Outside that the bone block holds recycled memory -- values like 1,980,040,969 --
#: which differ between two runs for reasons that are nobody's choreography, so ``creature`` (is it
#: a pose at all) is compared there and the number is not.  Found the hard way: comparing the raw
#: column called Bahamut's entrance NOT clean at +7 on 51 frames after the creature had left.
KEYS = ("H", "active", "bones", "creature", "root", "M", "prims")


def play(ef: int, container: Path, frames_csv: Path, game_root, timeout: float = 300.0) -> dict:
    """One pinned-dice run in a child process: the host's own ``run_effect``, with this file as the
    child so the dice are pinned before the plugin's first step."""
    bdir, sha = H.resolve_bin(None, game_root)
    if sha not in H.PINNED_BUILDS:
        return {"outcome": "error", "why": "the staged plugin is not the pinned build, and the "
                                           "generator's state word is addressed by RVA"}
    args = {"bin": str(bdir), "blob": str(container), "effnum": ef, "mode": "rework",
            "motion_frames": 1, "max_frames": 8000, "sha": sha, "caster": "player",
            "frames_csv": str(H._refuse_repo_path(frames_csv))}
    try:
        cp = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "_pinned_child",
                             json.dumps(args)], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"outcome": "timeout"}
    res = None
    for line in cp.stdout.splitlines():
        if line.startswith(H.RESULT_TAG):
            res = json.loads(line[len(H.RESULT_TAG):])
    res = res or {}
    res["outcome"] = H.classify(cp.returncode, cp.stderr, False, bool(res))
    res["stderr_tail"] = [ln for ln in (cp.stderr or "").splitlines() if ln.strip()][-2:]
    return res


def _rows(path: Path):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        t0 = [int(v) for v in r["t0"].strip("()").split()] if r.get("t0") else []
        pose = bool(r.get("active") not in ("", "0") and r.get("bones") == "True" and t0
                    and max(abs(v) for v in t0) < H.SANE_MAX_TRANS)
        r["creature"] = str(pose)
        r["root"] = r["t0"] if pose else ""
    return rows


def _key(row):
    return tuple(row.get(k, "") for k in KEYS)


def _h_changes(rows):
    return [(int(cur["frame"]), cur["H"]) for prev, cur in zip(rows, rows[1:])
            if cur["H"] != prev["H"]]


def first_difference(stock, other):
    """The first index at which ``other`` is not ``stock`` at the SAME frame, or None."""
    return next((i for i in range(min(len(stock), len(other))) if _key(other[i]) != _key(stock[i])),
                None)


def shifted_from(stock, other, n):
    """The smallest stock index E with other[i + n] == stock[i] on every column for all i >= E."""
    if len(other) != len(stock) + n:
        return None
    e = len(stock)
    for i in range(len(stock) - 1, -1, -1):
        if 0 <= i + n < len(other) and _key(other[i + n]) == _key(stock[i]):
            e = i
        else:
            break
    return e if e < len(stock) else None


def shifted_score(stock, other, n, start):
    """How many frames from ``start`` on equal stock N frames earlier, per column."""
    idx = [i for i in range(start, len(stock)) if 0 <= i + n < len(other)]
    return len(idx), {k: sum(1 for i in idx if other[i + n][k] == stock[i][k]) for k in KEYS}


def run_phase(ef: int, machine: str, state: int, n: int, game_root, reuse: bool = False) -> bool:
    tag = "ef%03d_%s_s%d_%+d" % (ef, machine, state, n)
    print("=" * 100)
    print("ef%03d %s state %d at %+d ticks" % (ef, machine, state, n))
    stock_path = Path(CORPUS) / ("ef%03d.bytes" % ef)
    blob = stock_path.read_bytes()
    spec = {"retime": {"effect": ef, "machine": machine, "state": state, "ticks": n,
                       "acknowledge_dynamic_ops": True, "acknowledge_unread_programs": True,
                       "acknowledge_engine_record": True,
                       "text": {"acknowledge_uncoretimed": True}}}
    try:
        b = RT.build_retime(spec, tag, blob=blob, game_root=game_root)
    except RT.RetimeError as exc:
        print("[FAIL] the kit refused this phase: %s" % " ".join(str(exc).split())[:300])
        return False
    if not b.ok:
        print("[FAIL] the kit's own self-check failed")
        return False
    asked = ([("acknowledge_dynamic_ops", len(b.dynamic))] if b.dynamic else []) + \
            ([("acknowledge_unread_programs", len(b.unread))] if b.unread else [])
    print("       the kit asks for: %s" % (", ".join("%s (%d)" % a for a in asked) or "nothing"))
    out = H._refuse_repo_path(OUT / tag)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"stock": stock_path, "retimed": out / "retimed.bytes",
             "unprogrammed": out / "unprogrammed.bytes"}
    paths["retimed"].write_bytes(b.patched)
    paths["unprogrammed"].write_bytes(b.unprogrammed)
    res, rows = {}, {}
    for name, p in paths.items():
        csv_path = out / ("%s.pinned.frames.csv" % name)
        if reuse:
            # re-score a run already on disc (the comparison changed, the engine did not).  A table
            # that is not there is a run that did not finish, and is reported as that.
            rows[name] = _rows(csv_path) if csv_path.exists() else []
            res[name] = ({"outcome": "ok", "native_frame_index": rows[name][-1]["frame"]}
                         if rows[name] else {"outcome": "no table on disc"})
            continue
        res[name] = play(ef, p, csv_path, game_root)
        rows[name] = _rows(csv_path) if res[name].get("outcome") == "ok" else []
    results = []

    def gate(ok, name, detail):
        results.append(bool(ok))
        print("[%s] %s\n       %s" % ("PASS" if ok else "FAIL", name, detail))

    # the stock and the retimed container must play; the one with the program edit left out is the
    # falsifier, and a falsifier that asserts or hangs has already said what it was built to say
    gate(all(res[k].get("outcome") == "ok" for k in ("stock", "retimed")),
         "H1 the stock and the retimed container play to their own end",
         ", ".join("%s: %s, %s frames" % (k, r.get("outcome"), r.get("native_frame_index"))
                   for k, r in res.items()))
    if not results[-1]:
        for k, r in res.items():
            if r.get("why") or r.get("stderr_tail"):
                print("       %s: %s %s" % (k, r.get("why", ""), r.get("stderr_tail", "")))
        return False
    s, a, m = rows["stock"], rows["retimed"], rows["unprogrammed"]
    gate(len(a) == len(s) + n, "H2 the retimed cinematic is exactly N frames longer",
         "stock %d frames, retimed %d (%+d)" % (len(s), len(a), len(a) - len(s)))
    first = first_difference(s, a)
    gate(first is not None and first > 0, "H3 nothing before the phase changed",
         "the two runs agree on every column for the first %s frame(s); the first difference is "
         "at frame %s" % (first, s[first]["frame"] if first is not None else "-"))
    e = shifted_from(s, a, n)
    phase_len = b.derivation.target.threshold + 1
    window = (e - first) if (e is not None and first is not None) else None
    total, score = shifted_score(s, a, n, first or 0)
    gate(e is not None and window is not None and window <= phase_len + RT.LOCK_WINDOW,
         "H4 after the phase it is the stock cinematic, N frames later",
         "%s; the frames that differ span %s stock frame(s) and the phase is %d ticks.  From the "
         "first difference on, frame f%+d equals stock frame f on: %s of %d frames"
         % (("every column matches from stock frame %s to the end (%d frames)"
             % (s[e]["frame"], len(s) - e)) if e is not None
            else "NO stock frame exists from which every column matches to the end",
            window if window is not None else "-", phase_len, n,
            ", ".join("%s %d" % (k, score[k]) for k in KEYS), total))
    hs, ha = _h_changes(s), _h_changes(a)
    cutf = int(s[first]["frame"]) if first is not None else 0
    late = [f for f, _h in hs if f >= cutf]
    want = [(f + n if f >= cutf else f, h) for f, h in hs]
    gate(ha == want and bool(late), "H5 every camera install after the cut moved by N, none before",
         "%d of %d projection-distance changes moved %+d (stock frames %s); %d stayed"
         % (len(late), len(hs), n, late[:6], len(hs) - len(late)))
    if not m:
        gate(True, "H6 the check can fail: without the program edit H4 does not hold where it held with it",
             "program edit left out: the engine did not play it to its end (%s)"
             % res["unprogrammed"].get("outcome"))
    else:
        em = shifted_from(s, m, n)
        _t, mscore = shifted_score(s, m, n, first or 0)
        gate((not results[3]) or em is None or em > e,
             "H6 the check can fail: without the program edit H4 does not hold where it held with it",
             "program edit left out: %s; from the first difference on it matches on %s of %d frames"
             % ("no stock frame from which every column matches" if em is None else
                "every column matches only from stock frame %s (retimed: %s)"
                % (s[em]["frame"], s[e]["frame"] if e is not None else "nowhere"),
                ", ".join("%s %d" % (k, mscore[k]) for k in KEYS), total))
    # H4 is the VERDICT; every other gate has to hold either way, and H7 holds the kit to it
    h4 = results[3]
    rest = all(r for i, r in enumerate(results) if i != 3)
    rec = RT.ENGINE_RECORD.get((ef, machine, state))
    gate(rec is not None and rec.verdict(n) == h4,
         "H7 the kit's engine record says what this run says",
         "retime.ENGINE_RECORD[(%d, %r, %d)]: %s; this run: %s"
         % (ef, machine, state, RT.engine_length_note(rec, n), "clean" if h4 else "NOT clean"))
    print("       built: %s (sha256 %s)" % (paths["retimed"], b.sha_out[:16]))
    return rest and results[-1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default=None, help="one phase, as EF:MACHINE:STATE (e.g. 227:c0:2)")
    ap.add_argument("--ticks", type=int, default=None,
                    help="one length for every phase (default: every length each phase's record lists)")
    ap.add_argument("--game", default=None)
    ap.add_argument("--reuse", action="store_true",
                    help="re-score the per-frame tables already on disc instead of running the engine")
    a = ap.parse_args(argv)
    bad = RT.check_record()
    print("[%s] H0 every row of retime.ENGINE_RECORD agrees with its own rule%s"
          % ("PASS" if not bad else "FAIL", "".join("\n       - " + x for x in bad)))
    game_root = config.find_game_path(a.game)
    phases = PHASES
    if a.only:
        ef, machine, state = a.only.split(":")
        phases = ((int(ef), machine, int(state)),)
    ok = []
    for ef, machine, state in phases:
        rec = RT.ENGINE_RECORD.get((ef, machine, state))
        lengths = ((a.ticks,) if a.ticks is not None
                   else tuple(sorted((rec.clean + rec.not_clean) if rec else (24,))))
        ok += [run_phase(ef, machine, state, n, game_root, a.reuse) for n in lengths]
    print("\n%d of %d run(s) agree with the kit's engine record and hold every other gate"
          % (sum(ok), len(ok)))
    return 0 if all(ok) and not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
