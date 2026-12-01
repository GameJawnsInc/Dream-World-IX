r"""THE KIT RETIME'S PARITY BOARD: the kit's carried program reader, held to the study's own.

    py studies/custom-summons/tier-w/retime_kit_parity.py            # the whole corpus
    py studies/custom-summons/tier-w/retime_kit_parity.py --root DIR # another extraction root

The kit's ``summons/mips.py``, ``mips_annot.py``, ``phases.py`` and ``retime_program.py`` are a
dependency-closure CARRY of the tier-r disassembler, the phase recovery and ``retime_derive.py``.  A
carry is only as good as the proof that nothing changed on the way, and that proof is this board:

* **P1  the phase recovery agrees on every program image in the corpus.**  ``repr`` of the study's
  ``Recovery`` and of the kit's, image by image.  The study is handed its host-call dictionary; the
  kit is handed none.  The dictionary only names the calls a phase makes, so the two structures must
  match once the names are blanked, and a mismatch anywhere else fails the gate;
* **P2  the retime derivation agrees on every clock-guarded phase**, at several N including 0: the
  same threshold, the same guard site, the same edit set byte for byte, or the same refusal;
* **P3  the kit reproduces the cast-proven edit set.**  On Bahamut's entrance (ef227, c0, state 0)
  at +48 ticks the kit's derived edits equal ``w3_program_edits.PROGRAM_EDITS``, the hand-derived
  set that was cast in game on 2026-07-26;
* **P4  the two counts the kit's docstring quotes are the counts measured here.**

Needs the extracted corpus (``C:\gd\SCRATCH\summon-format\ef*.bytes``, or ``--root``).  Reads only.
Exit code 0 only if every gate passes.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_STUDY = os.path.dirname(_HERE)
_REPO = os.path.dirname(os.path.dirname(_STUDY))
for _p in (os.path.join(_REPO, "ff9mapkit"), _HERE, os.path.join(_STUDY, "tier-r"),
           os.path.join(_STUDY, "thomas-swap", "disasm")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ff9mapkit                                              # noqa: E402

# a study script that imported an installed kit would hold the wrong copy to the study
assert os.path.normcase(os.path.abspath(ff9mapkit.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), ff9mapkit.__file__

import tier_r_disasm as ST                                    # noqa: E402
import summon_inspect as SS                                   # noqa: E402
import retime_derive as SRD                                   # noqa: E402
import w3_program_edits as PE                                 # noqa: E402
import summon_camera as SW                                    # noqa: E402
from ff9mapkit.summons import mips as KT                      # noqa: E402
from ff9mapkit.summons import phases as KS                    # noqa: E402
from ff9mapkit.summons import retime_program as KRD           # noqa: E402

#: the stretches P2 derives at.  0 is the identity; the others cross a shift change on some targets
#: and none on others, in both directions.
PROBE_N = (0, 7, 48, -5)

#: the counts the kit's ``retime_program`` docstring quotes
EXPECT_PHASES, EXPECT_DERIVABLE = 85, 45

_HLE_NAME = re.compile(r"hle_name=(?:'[^']*'|\"[^\"]*\"|None)")
_NAME = re.compile(r"\bname=(?:'[^']*'|\"[^\"]*\"|None)")
_CONF = re.compile(r"\bconfidence=(?:'[^']*'|\"[^\"]*\"|None)")


def _blank_names(s: str) -> str:
    """The study labels host calls from its dictionary; the kit carries none.  Blank the labels.

    Exactly three fields come out of that dictionary: a call's ``hle_name``, an ``HleCall``'s
    ``name`` and its ``confidence``.  Every other character of the two structures must match.
    """
    return _CONF.sub("confidence=_", _NAME.sub("name=_", _HLE_NAME.sub("hle_name=_", s)))


def _derive_row(mod, blob, ef, image, state):
    refusal = mod.DeriveRefusal
    try:
        t = mod.analyse_target(blob, ef, image, state)
    except refusal as exc:
        return ("refused", str(exc).splitlines()[0])
    if not t.derivable:
        return ("refused", t.refusals[0])
    row = ["derivable", t.threshold, t.guard_off, t.guard_file_off, t.image_base,
           len(t.reciprocals), t.peer_count, len(t.retuned)]
    for n in PROBE_N:
        try:
            if n == 0:
                edits = mod.assert_identity(t, blob)
            else:
                edits = mod.build_edits(t, blob, n)
            row.append((n, tuple((o, ln, bytes(nb)) for o, ln, nb, _why in edits)))
        except refusal as exc:
            row.append((n, "refused", str(exc).splitlines()[0]))
    return tuple(row)


def run(root: str) -> int:
    paths = sorted(glob.glob(os.path.join(root, "ef*.bytes")))
    if not paths:
        print("no corpus under %s -- nothing to hold the kit to" % root)
        return 2
    ops = SS._load_ops()
    images = recov_bad = 0
    bad_rows = []
    clean = 0
    targets = []
    blobs = {}
    for p in paths:
        src = os.path.splitext(os.path.basename(p))[0]
        try:
            ef = int(src[2:])
        except ValueError:
            continue
        with open(p, "rb") as fh:
            blob = fh.read()
        try:
            s_imgs = ST.id3_images(blob, src)
            k_imgs = KT.id3_images(blob, src)
        except Exception as exc:
            bad_rows.append("%s: could not list images (%s)" % (src, exc))
            recov_bad += 1
            continue
        if [(i.chunk_slot, i.header_rel, i.payload, i.program_offsets) for i in s_imgs] != \
                [(i.chunk_slot, i.header_rel, i.payload, i.program_offsets) for i in k_imgs]:
            bad_rows.append("%s: the image list differs" % src)
            recov_bad += 1
            continue
        for si, ki in zip(s_imgs, k_imgs):
            images += 1
            try:
                s_rec = SS.recover(si, ops)
            except Exception as exc:
                s_rec = "RAISED %s: %s" % (type(exc).__name__, exc)
            try:
                k_rec = KS.recover(ki)
            except Exception as exc:
                k_rec = "RAISED %s: %s" % (type(exc).__name__, exc)
            if _blank_names(repr(s_rec)) != _blank_names(repr(k_rec)):
                recov_bad += 1
                bad_rows.append("%s: the recovery differs" % si.label)
                continue
            if isinstance(k_rec, str) or k_rec.verdict != "clean" or k_rec.machine is None:
                continue
            clean += 1
            for ph in k_rec.machine.phases:
                if any(t.threshold is not None and t.guard_reg_is_clock
                       for t in ph.case.transitions):
                    targets.append((ef, ki.label, ph.state))
                    blobs[ef] = blob
    ok1 = recov_bad == 0 and images > 0
    print("[%s] P1 the phase recovery agrees on every program image" % ("PASS" if ok1 else "FAIL"))
    print("       %d containers, %d images, %d clean machines, %d differ" % (
        len(paths), images, clean, recov_bad))
    for r in bad_rows[:12]:
        print("       - %s" % r)

    derivable = diff = 0
    drows = []
    for ef, image, state in targets:
        a = _derive_row(SRD, blobs[ef], ef, image, state)
        b = _derive_row(KRD, blobs[ef], ef, image, state)
        if a != b:
            diff += 1
            drows.append("%s s%d: study %s / kit %s" % (image, state, str(a)[:90], str(b)[:90]))
        if b[0] == "derivable" and not (isinstance(b[8], tuple) and len(b[8]) == 3):
            derivable += 1
    ok2 = diff == 0 and bool(targets)
    print("[%s] P2 the retime derivation agrees on every clock-guarded phase" % (
        "PASS" if ok2 else "FAIL"))
    print("       %d phases at N in %s, %d differ" % (len(targets), list(PROBE_N), diff))
    for r in drows[:12]:
        print("       - %s" % r)

    ok3, detail3 = False, "ef227 is not in the corpus"
    p227 = os.path.join(root, "ef227.bytes")
    if os.path.exists(p227):
        with open(p227, "rb") as fh:
            b227 = fh.read()
        try:
            d = KRD.derive(b227, 227, "ef227:c0", 0, PE.N_TICKS)
            got = sorted((o, ln, bytes(nb)) for o, ln, nb, _w in d.edits)
            want = sorted((o, ln, bytes(nb)) for o, ln, nb, _w in PE.PROGRAM_EDITS)
            # the hand-derived set carries one write that equals stock (the audit wrote both peer
            # copies of a half that does not change); a derived set never emits a no-op, so compare
            # what each actually CHANGES
            chg = lambda rows: sorted((o + i, nb[i]) for o, ln, nb in rows       # noqa: E731
                                      for i in range(ln) if b227[o + i] != nb[i])
            ok3 = chg(got) == chg(want) and bool(chg(got))
            detail3 = ("%d derived sites, %d hand-derived; %d changed bytes each, identical: %s"
                       % (len(got), len(want), len(chg(got)), ok3))
        except Exception as exc:
            detail3 = "%s: %s" % (type(exc).__name__, exc)
    print("[%s] P3 the kit reproduces Bahamut's cast-proven edit set at %+d" % (
        "PASS" if ok3 else "FAIL", PE.N_TICKS))
    print("       %s" % detail3)

    ok4 = len(targets) == EXPECT_PHASES and derivable == EXPECT_DERIVABLE
    print("[%s] P4 the counts the kit quotes are the counts measured" % ("PASS" if ok4 else "FAIL"))
    print("       %d clock-guarded phases (quoted %d), %d pass the N=0 identity gate (quoted %d)"
          % (len(targets), EXPECT_PHASES, derivable, EXPECT_DERIVABLE))

    passed = sum((ok1, ok2, ok3, ok4))
    print("\n%d of 4 gates pass" % passed)
    return 0 if passed == 4 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=None, help="the extraction root holding ef*.bytes")
    a = ap.parse_args(argv)
    return run(a.root or SW.SCRATCH_CORPUS)


if __name__ == "__main__":
    raise SystemExit(main())
