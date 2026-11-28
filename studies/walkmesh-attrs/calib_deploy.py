"""Deploy the CALIBRATION copy of the rung-0 bench (bench/tri0calib.field.toml -> field 30914) with the PRE-FIX
after-battle handler: the same field as 30913, but the tag-10 handler neither resets the walkmesh triangle mask nor
re-registers the footsteps -- the shape it had before the walkmesh-attrs change. rung0_strip.py's C1 needs it: an
instrument that cannot show the defect cannot show the fix.

The swap is IN-PROCESS and for this run only (content.reinit's two functions are replaced on the module the build
calls through, `build._install_after_battle` -> `_reinit.add_reinit` / `_reinit.add_footstep_restore`); nothing in the
repo changes. Run from <checkout>/ff9mapkit:

    py ../studies/walkmesh-attrs/calib_deploy.py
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

from ff9mapkit.content import region as _region  # noqa: E402
from ff9mapkit.content import reinit as _reinit  # noqa: E402
from ff9mapkit.eb import edit, opcodes  # noqa: E402


def _prefix_add_reinit(eb_bytes, *, with_fade=True, fade_frames=16, tag=_reinit.REINIT_TAG, prologue=b"",
                       restore=b""):
    """content.reinit.add_reinit as it was before the change (git show 0e5a6007:ff9mapkit/ff9mapkit/content/reinit.py)."""
    body = bytes(prologue)
    if with_fade:
        body += opcodes.fade_filter(2, fade_frames, 0, 0, 0, 0)
    body += _region.if_block(_reinit.GRANT_GATE, opcodes.ENABLE_MOVE) + opcodes.RETURN
    return edit.add_function(eb_bytes, 0, tag, body)


_reinit.add_reinit = _prefix_add_reinit
_reinit.add_footstep_restore = lambda eb_bytes, **_k: (eb_bytes, b"")

sys.argv = ["deploy_field.py", str(HERE / "bench" / "tri0calib.field.toml"), "--id", "30914", "--name", "TRI0C",
            "--text-block", "30914"]
runpy.run_path(str(ROOT / "tools" / "deploy_field.py"), run_name="__main__")
