r"""THE KIT RETIME OVER EVERY STOCK EFFECT: what `summon-retime` says, and whether it is true.

    py studies/custom-summons/tier-w/retime_corpus_check.py            # all 372 stock effects
    py studies/custom-summons/tier-w/retime_corpus_check.py --root DIR # another extraction root

The kit's retime takes any stock summon.  This board runs it on all of them and holds six things:

* **C1  `clocks` never raises.**  Every container gets a read-out, including the 360 that have
  nothing to retime (they must say so, not fail);
* **C2  every RETIMABLE verdict is the builder's own.**  For each phase `clocks` marks RETIMABLE,
  the scaffold is emitted, parsed back, and built: at ``ticks = 0`` it must change ZERO bytes and
  leave the text sequence byte-identical;
* **C3  a scaffold built at a real length passes every gate**: at every length the phase's engine
  record lists as clean, with the acknowledgements the scaffold asks for granted;
* **C4  a scaffold with its acknowledgements WITHHELD is refused**, for every phase whose scaffold
  asks for one.  An acknowledgement nobody has to give is not a gate;
* **C6  a length nobody ran is decided by the record's rule, and says so.**  At +5, which no row
  lists: where the rule calls it not clean (Ark, a multiple of 8) the build is refused and builds
  once acknowledged; where the rule calls it clean (Bahamut's entrance, any length) it builds with
  no acknowledgement and the report says the length was NOT run on the engine;
* **C5  the refusals are named.**  Every phase that is not RETIMABLE carries a reason, and the
  reasons are tallied by clock so the table in the docs can be checked against this run.  A phase
  that BUILDS but has no clean run on the game's effect engine (`retime.ENGINE_RECORD`) is one of
  them: it is counted under its own heading, never as retimable.

Needs the extracted corpus (``C:\gd\SCRATCH\summon-format\ef*.bytes``) and the game install (the
outer text clock is read from it).  Reads only: nothing is staged, nothing is deployed.
"""
from __future__ import annotations

import argparse
import collections
import glob
import os
import sys
import tomllib

_HERE = os.path.dirname(os.path.abspath(__file__))
_STUDY = os.path.dirname(_HERE)
_REPO = os.path.dirname(os.path.dirname(_STUDY))
sys.path.insert(0, os.path.join(_REPO, "ff9mapkit"))

import ff9mapkit                                              # noqa: E402

assert os.path.normcase(os.path.abspath(ff9mapkit.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), ff9mapkit.__file__

from ff9mapkit import config                                  # noqa: E402
from ff9mapkit.summons import phases as S                     # noqa: E402
from ff9mapkit.summons import retime as RT                    # noqa: E402

DEFAULT_ROOT = os.environ.get("FF9_SUMMON_SCRATCH", r"C:\gd\SCRATCH\summon-format")

#: a length no phase's record lists as RUN, so C6 sees each record's RULE decide it
OFF_RECORD = 5


def _clock_of(reason: str) -> str:
    r = reason.lower()
    if "engine record" in r[:80]:
        return "builds, not clean on the engine"
    if r.startswith("e1") or "program" in r[:40]:
        return "E1 program"
    if r.startswith("e2") or "sequence" in r[:40]:
        return "E2 sequence"
    if "no lock pair" in r or "trails it" in r or "no span to lengthen" in r:
        return "no usable camera lock"
    if "shot" in r[:12]:
        return "E3 camera"
    if "text" in r or "sequence.seq" in r:
        return "E4 outer text"
    return "other"


def run(root: str, game_root, verbose: bool) -> int:
    paths = sorted(glob.glob(os.path.join(root, "ef*.bytes")))
    if not paths:
        print("no corpus under %s" % root)
        return 2
    raised, with_machine, rows = [], 0, []
    for p in paths:
        src = os.path.splitext(os.path.basename(p))[0]
        try:
            ef = int(src[2:])
        except ValueError:
            continue
        with open(p, "rb") as fh:
            blob = fh.read()
        try:
            lines = RT.clocks_lines(blob, ef, game_root)
        except Exception as exc:
            raised.append("ef%03d: %s: %s" % (ef, type(exc).__name__, str(exc)[:120]))
            continue
        if not lines or "NOTHING TO RETIME" in lines[0]:
            continue
        with_machine += 1
        recs = [r for r in S.recover_container(blob, src) if r.verdict == "clean" and r.machine]
        rep = RT.effect_report(blob, ef, game_root, RT.LOCK_WINDOW, True)
        for bf in rep.boundaries:
            ok, why, acks = RT.retimable(blob, ef, bf.machine.split(":")[-1], bf.state, game_root)
            rows.append((ef, bf.machine.split(":")[-1], bf.state, ok, why, acks, blob))
        if verbose:
            print("ef%03d: %d machine(s), %d boundar(ies), %d retimable"
                  % (ef, len(recs), len(rep.boundaries),
                     sum(1 for r in rows if r[0] == ef and r[3])))

    ok1 = not raised
    print("[%s] C1 `clocks` never raises" % ("PASS" if ok1 else "FAIL"))
    print("       %d containers read, %d carry a clean state machine, %d raised"
          % (len(paths), with_machine, len(raised)))
    for r in raised[:10]:
        print("       - %s" % r)

    yes = [r for r in rows if r[3]]
    bad2, bad3, bad4, bad6, need_ack, builds = [], [], [], [], 0, 0
    for ef, machine, state, _ok, _why, acks, blob in yes:
        tag = "ef%03d %s s%d" % (ef, machine, state)
        try:
            text = RT.scaffold_text(blob, ef, machine, state, game_root)
            spec = RT.check_spec(tomllib.loads(text), tag)
        except Exception as exc:
            bad2.append("%s: the scaffold did not emit or parse (%s)" % (tag, str(exc)[:120]))
            continue
        r = spec["retime"]
        asks = [k for k in ("acknowledge_dynamic_ops", "acknowledge_unread_programs",
                            "acknowledge_engine_record") if k in r]
        tasks = [k for k in ("acknowledge_uncoretimed",) if k in r.get("text", {})]
        if asks or tasks:
            need_ack += 1
            try:
                RT.build_retime(spec, tag, blob=blob, game_root=game_root)
                bad4.append("%s: built with %s withheld" % (tag, ", ".join(asks + tasks)))
            except RT.RetimeError:
                pass
        for k in asks:
            r[k] = True
        for k in tasks:
            r["text"][k] = True
        try:
            b0 = RT.build_retime(spec, tag, blob=blob, game_root=game_root)
            if b0.patched != blob or b0.text.data != open(b0.text.path, "rb").read() or not b0.ok:
                bad2.append("%s: the identity scaffold is not the identity" % tag)
        except Exception as exc:
            bad2.append("%s: the identity scaffold did not build (%s)" % (tag, str(exc)[:160]))
            continue
        rec = RT.ENGINE_RECORD.get((ef, machine, state))
        for n in (rec.clean if rec else ()):
            r["ticks"] = n
            builds += 1
            try:
                b = RT.build_retime(spec, tag, blob=blob, game_root=game_root)
                fails = [c.title for c in b.checks if not c.ok and not c.skipped]
                if fails:
                    bad3.append("%s at %+d: %s" % (tag, n, fails[0]))
                elif b.patched == blob:
                    bad3.append("%s at %+d: nothing changed" % (tag, n))
            except RT.RetimeError as exc:
                bad3.append("%s at %+d: refused (%s)" % (tag, n, " ".join(str(exc).split())[:140]))
        # C6: a length nobody ran on the engine, decided by the row's rule
        r["ticks"] = OFF_RECORD
        r.pop("acknowledge_engine_record", None)
        if rec is None or rec.was_run(OFF_RECORD):
            bad6.append("%s: C6 needs a record that did not run %+d" % (tag, OFF_RECORD))
        elif rec.verdict(OFF_RECORD):
            try:
                b = RT.build_retime(spec, tag, blob=blob, game_root=game_root)
                text = "\n".join(RT.describe(b))
                if not b.ok or "%+d was NOT run on the engine" % OFF_RECORD not in text:
                    bad6.append("%s at %+d: the rule allows it, and the build or its report is wrong"
                                % (tag, OFF_RECORD))
            except RT.RetimeError as exc:
                bad6.append("%s at %+d: the rule allows it and it was refused (%s)"
                            % (tag, OFF_RECORD, " ".join(str(exc).split())[:120]))
        else:
            try:
                RT.build_retime(spec, tag, blob=blob, game_root=game_root)
                bad6.append("%s at %+d built without the acknowledgement" % (tag, OFF_RECORD))
            except RT.RetimeError as exc:
                if "ENGINE RECORD" not in str(exc) or "NOT run on the engine" not in str(exc):
                    bad6.append("%s at %+d refused for another reason (%s)"
                                % (tag, OFF_RECORD, " ".join(str(exc).split())[:120]))
            r["acknowledge_engine_record"] = True
            try:
                b = RT.build_retime(spec, tag, blob=blob, game_root=game_root)
                if not b.ok:
                    bad6.append("%s at %+d: acknowledged, and the self-check failed"
                                % (tag, OFF_RECORD))
            except RT.RetimeError as exc:
                bad6.append("%s at %+d: acknowledged, still refused (%s)"
                            % (tag, OFF_RECORD, " ".join(str(exc).split())[:120]))
        r.pop("acknowledge_engine_record", None)
    ok2 = not bad2 and bool(yes)
    print("[%s] C2 every RETIMABLE phase scaffolds to the identity" % ("PASS" if ok2 else "FAIL"))
    print("       %d retimable phase(s) of %d clock boundaries in %d effect(s); %d not the identity"
          % (len(yes), len(rows), len({r[0] for r in yes}), len(bad2)))
    for r in bad2[:10]:
        print("       - %s" % r)
    ok3 = not bad3 and bool(yes)
    print("[%s] C3 every scaffold builds at every clean length on record, every gate passing"
          % ("PASS" if ok3 else "FAIL"))
    print("       %d build(s), %d failed" % (builds, len(bad3)))
    for r in bad3[:10]:
        print("       - %s" % r)
    ok4 = not bad4
    print("[%s] C4 a scaffold with an acknowledgement withheld is refused" % (
        "PASS" if ok4 else "FAIL"))
    print("       %d scaffold(s) ask for one; %d built anyway" % (need_ack, len(bad4)))
    for r in bad4[:10]:
        print("       - %s" % r)

    ok6 = not bad6 and bool(yes)
    print("[%s] C6 a length nobody ran is decided by the record's rule, and says so"
          % ("PASS" if ok6 else "FAIL"))
    print("       %d phase(s) tried at %+d; %d wrong" % (len(yes), OFF_RECORD, len(bad6)))
    for r in bad6[:10]:
        print("       - %s" % r)

    no = [r for r in rows if not r[3]]
    unnamed = [r for r in no if not r[4].strip()]
    tally = collections.Counter(_clock_of(r[4]) for r in no)
    ok5 = not unnamed
    print("[%s] C5 every refusal names its reason" % ("PASS" if ok5 else "FAIL"))
    print("       %d phase(s) refused: %s"
          % (len(no), ", ".join("%s %d" % kv for kv in tally.most_common())))
    print("\nRETIMABLE: %s" % ", ".join("ef%03d %s s%d" % r[:3] for r in yes))
    if verbose:
        for ef, machine, state, _ok, why, _acks, _b in no:
            print("  no  ef%03d %s s%-3d %s" % (ef, machine, state, why[:170]))
    passed = sum((ok1, ok2, ok3, ok4, ok5, ok6))
    print("\n%d of 6 gates pass" % passed)
    return 0 if passed == 6 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--game", default=None)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    return run(a.root, config.find_game_path(a.game), a.verbose)


if __name__ == "__main__":
    raise SystemExit(main())
