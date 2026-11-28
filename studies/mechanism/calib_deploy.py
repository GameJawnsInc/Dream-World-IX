"""Deploy the CALIBRATION copy of the rung-0 bench (bench/mech0calib.field.toml -> field 30966) with the two defects
the checks exist to catch: Main_Init closes the gap UNCONDITIONALLY (the OFF state whatever the flag says) and the
after-battle handler replays NOTHING. rung0_mech.py's CAL-C1 / CAL-D2 must red on it -- an instrument that cannot show
the defect cannot show the fix.

The swap is IN-PROCESS and for this run only (the build calls through `build._mechanism.replay_block` and
`build._install_after_battle`); nothing in the repo changes. Run from <checkout>/ff9mapkit:

    py ../studies/mechanism/calib_deploy.py
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

from ff9mapkit import build as BLD  # noqa: E402
from ff9mapkit.content import mechanism as _mech  # noqa: E402

_mech.replay_block = lambda m: _mech.settle(m, False)            # defect 1: the flag is never read on entry
_orig_after_battle = BLD._install_after_battle
BLD._install_after_battle = lambda eb, project, cam_restore, mechanisms=b"": _orig_after_battle(
    eb, project, cam_restore, b"")                                # defect 2: no replay after a battle

sys.argv = ["deploy_field.py", str(HERE / "bench" / "mech0calib.field.toml"), "--id", "30966", "--name", "MECH0C",
            "--text-block", "30966"]
runpy.run_path(str(ROOT / "tools" / "deploy_field.py"), run_name="__main__")
