"""Walk one room of this zone in the game: Highgale Heights' walk (tools/zonekit/borrow.py) with this zone's own spots.

    HG_ROOM=<key> py tools/play.py studies/@SLUG@/blockout/walk_room.py
"""
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / "tools"))
from zonekit.borrow import borrow  # noqa: E402

borrow(__file__, globals())

_keys = [k.strip() for k in os.environ.get("HG_ROOM", "").split(",") if k.strip()]     # asked before the game is started, not after
if not _keys or [k for k in _keys if k not in RM.ROOMS]:                               # noqa: F821 -- RM comes with the borrowed walk
    raise SystemExit(f"HG_ROOM=<key> py tools/play.py {Path(__file__).as_posix()}: HG_ROOM is one of {', '.join(RM.ORDER)}, or several with commas")  # noqa: F821

# room key -> {"spots": [(x, z), ...], "events": [(name, (stand x, z), face), ...]}. Put a spot behind every front piece,
# beside every person and at the end of every way; an event is a press that must be answered by its own text.
SPOTS = {
}
