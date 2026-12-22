"""Walk one room of this zone in the game: Highgale Heights' walk (tools/zonekit/borrow.py) with this zone's own spots.

    HG_ROOM=<key> py tools/play.py studies/@SLUG@/blockout/walk_room.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / "tools"))
from zonekit.borrow import borrow  # noqa: E402

borrow(__file__, globals())

# room key -> {"spots": [(x, z), ...], "events": [(name, (stand x, z), face), ...]}. Put a spot behind every front piece,
# beside every person and at the end of every way; an event is a press that must be answered by its own text.
SPOTS = {
}
