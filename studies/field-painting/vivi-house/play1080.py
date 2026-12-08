"""Run a harness scenario with the game window at 1920x1080 instead of the harness's 1280x720.

    py studies/field-painting/vivi-house/play1080.py studies/field-painting/vivi-house/ring_check.py

``tools/play.py`` has no window-size option, and a scenario cannot set one (the game is up before ``run(g)``).
This swaps ``harness.session.launch_args`` for this process only (``Session._launch_args`` looks the name up on
every call) and then runs ``play.py`` as usual, with every other argument passed through.

Why it matters here: whether the wrap line along a piece's far edge reaches a screen pixel depends on where that
edge falls between pixel centres. At 1280x720 the fence's far edge lands 0.47 texel from the nearest pixel centre,
which samples about 3% across the wrap, so the frames before and after the fix were identical there. At 1920x1080
it lands 0.26 texel from one, about 24%, and the line shows.
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import harness.session as hs  # noqa: E402

_launch_args = hs.launch_args
hs.launch_args = lambda w, h, monitor=0: _launch_args(1920, 1080, monitor)
sys.argv = [str(ROOT / "tools" / "play.py")] + sys.argv[1:]
runpy.run_path(str(ROOT / "tools" / "play.py"), run_name="__main__")
