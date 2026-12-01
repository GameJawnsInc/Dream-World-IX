"""Rung 1 (studies/mechanism/PLAN.md): deploy a `--native` fork of stock 704 (Gizamaluke's Bell Room) FOUR times:

  30967 BELL704M  the EAST bell door rung as stock rings it -- a once lever with the kit's "!" bubble
  30968 BELL704P  the plain fork, the control: today's fork boots with that door walkable (no tile or triangle op)
  30969 BELL704T  the same door as a TOGGLE with no bubble, every pull's Wait CUT to 2 ticks -- as the speed booster or
                  an animation on another camera cut it: the ON play is stopped by its settle op before it lands, which
                  leaves the engine's -1 stop marker on frame 4. Each play's endpoint-hold reset must clear it, so the
                  way back still plays the door shut
  30970 BELL704C  CALIBRATION: 30969 built WITHOUT that reset -- the way back must stop on the stale marker (the door
                  drawn open with 3827 clear). If it does not, 30969's check proves nothing.

The import's scene and walkmesh are the user's own install's bytes, so the fork lives OUTSIDE the repo (pass its
directory); this script writes the lab tomls beside it and deploys them. None writes text: the fork keeps its donor's
REAL text block (51), and a kit line there would overwrite the base game's dialogue -- the lever is the mechanism's own
press zone, not a [[choice]]. The cut waits and the missing reset are IN-PROCESS swaps for their deploy only.

    py -m ff9mapkit import 704 --native --out <dir>                 # from <checkout>/ff9mapkit
    py ../studies/mechanism/rung1_deploy.py <dir>

The carried door (the `[[gateway_carry]]` from donor region 7) keys on stock bit 3827 -- it warps to 706 once the bit is
set -- so the lever sets 3827 itself, given as an index (a stock bit with its stock meaning: the east bell door rung).
Replay copied from stock (test2_188.txt:133-140 Init, :207-214 Reinit): `if !3827 EnablePathTriangle(212, 0)`;
`if 3827 ResetTileAnimation(0, 0); ResetTileAnimation(1, 0)` (+ the bell, overlay 20 -- anim 4's frame 0, the only one
of its frames 20-22 the donor shows at load). The ring (:1286-1310): sound 1312, RunTileAnimationEx(0,0,4) + speed 256,
the same for animation 1, triangle 212 open. The press zone (x 350..650, z 1250..1550: triangles 145/166/164/201) sits
south of the entrance-510 arrival (506, 1669) so the arrival shots carry no "!", and clear of region 7
((912,2967),(592,3132),(188,1828),(638,1828)), whose carried SpeakBTN softlocks on Confirm.
"""
from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

from ff9mapkit.content import mechanism as _mech  # noqa: E402
from ff9mapkit.eb import opcodes  # noqa: E402

ZONE = "[[350, 1250], [650, 1250], [650, 1550], [350, 1550]]"
MECHANISM = f"""
# --- [[mechanism]] rung 1 (studies/mechanism/PLAN.md): the east bell door, rung as stock 704 rings it.
[[mechanism]]
name = "bell_door"
flag = 3827
zone = {ZONE}
bubble = true
anim = [{{ index = 0, range = [0, 4], settle = "hidden" }}, {{ index = 1, range = [0, 4], settle = "hidden" }}]
hide = [20]                 # the bell (anim 4 frame 0); its frames 21-22 load hidden
open = {{ tris = [212] }}
sfx = 1312
"""
TOGGLE = MECHANISM.replace('flag = 3827\n', 'flag = 3827\nmode = "toggle"\n').replace("bubble = true\n", "")
assert 'mode = "toggle"' in TOGGLE and "bubble" not in TOGGLE

CUT = 2                            # ticks: the 704 door's play needs 6 -- cut, its settle op beats the stop marker


def _cut_waits():
    """Every pull's Wait cut to CUT ticks (as the booster / an off-camera animation would cut it)."""
    real = _mech.wait
    _mech.wait = lambda n: opcodes.wait(min(int(n), CUT)) if n > 0 else b""
    return lambda: setattr(_mech, "wait", real)


def _no_reset():
    """Anim.play without the endpoint-hold reset -- the pre-fix shape (the calibration's defect)."""
    real = _mech.Anim.play

    def play(self, forward=True):
        out = real(self, forward)
        return out[out.index(bytes([_mech.RUN_TILE_ANIMATION_EX])):]
    _mech.Anim.play = play
    return lambda: setattr(_mech.Anim, "play", real)


LABS = (  # file, id, name, mechanism text, in-process swaps
    ("mech.field.toml", 30967, "BELL704M", MECHANISM, ()),
    ("plain.field.toml", 30968, "BELL704P", "", ()),
    ("toggle.field.toml", 30969, "BELL704T", TOGGLE, (_cut_waits,)),
    ("togglecal.field.toml", 30970, "BELL704C", TOGGLE, (_cut_waits, _no_reset)),
)


def lab_tomls(fork: Path) -> list:
    srcs = [p for p in fork.glob("*.field.toml") if p.name not in {n for n, *_ in LABS}]
    assert len(srcs) == 1, f"expected the import's one .field.toml in {fork}, found {[p.name for p in srcs]}"
    src = srcs[0].read_text(encoding="utf-8")
    assert re.search(r"(?m)^source_field = 704\b", src), "not a fork of field 704"
    assert re.search(r'(?m)^bgs = "', src), "not a --native fork (no [field] bgs)"
    out = []
    for fname, fid, name, extra, swaps in LABS:
        body = re.sub(r"(?m)^id = \d+", f"id = {fid}", src, count=1)
        body = re.sub(r'(?m)^name = "[^"]*"', f'name = "{name}"', body, count=1)
        (fork / fname).write_text(body + extra, encoding="utf-8", newline="\n")
        out.append((fork / fname, fid, name, swaps))
    return out


def main() -> None:
    fork = Path(sys.argv[1]).resolve()
    for path, fid, name, swaps in lab_tomls(fork):
        undo = [swap() for swap in swaps]
        try:
            sys.argv = ["deploy_field.py", str(path), "--id", str(fid), "--name", name]
            runpy.run_path(str(ROOT / "tools" / "deploy_field.py"), run_name="__main__")
        finally:
            for u in reversed(undo):
                u()


if __name__ == "__main__":
    main()
