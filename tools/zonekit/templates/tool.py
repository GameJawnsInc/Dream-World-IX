"""@TOOL@ for this zone: Highgale Heights' tool of the same name, run from here (tools/zonekit/borrow.py)."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / "tools"))
from zonekit.borrow import borrow  # noqa: E402

borrow(__file__, globals())
