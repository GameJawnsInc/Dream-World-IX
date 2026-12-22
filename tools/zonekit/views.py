"""What the game shows of a room's picture, worked out from the plan's numbers alone.

A room's canvas is larger than the game's screen: 448 rows and more, of which the game shows 224 at a time, centred on
the walker. So a thing can be on the canvas, look right in every render, and never be seen by a player. Highgale's Signal Tower
and the view from its Bell Loft were first built that way, and nine of its fourteen briefs ranked something this cuts off.

The rule (measured in three Highgale rooms, 50 frames; studies/aerie-campaign/artpass/ARTPASS.md, *The game's window*): the window is
398 x 224 game pixels, centred on the walker's feet raised 324 units, and it stops at the canvas's edges.
``studies/aerie-campaign/artpass/art.py window`` prints the same arithmetic as a table once a room has a plan.
"""
from __future__ import annotations

import math
import sys

from . import registry as R

WINDOW = (398.0, 224.0)          # what the game shows of a canvas, in game pixels
AIM_UP = 324.0                   # the point over the walker's feet it is centred on
MARGIN = 10.0                    # a thing this close to the window's edge does not count as shown
READS = 10.0                     # game pixels: under about this many nothing reads as itself
_D = math.sqrt(0.5)
FACES = {"south": (0.0, -1.0, 0.0), "north": (0.0, 1.0, 0.0), "east": (1.0, 0.0, 0.0), "west": (-1.0, 0.0, 0.0),
         "up": (0.0, 0.0, 1.0), "southeast": (_D, -_D, 0.0), "southwest": (-_D, -_D, 0.0), "northeast": (_D, _D, 0.0),
         "northwest": (-_D, _D, 0.0)}  # (east, north, up)
EDGE_ON = math.sin(math.radians(15.0))      # a face this near the line of sight is a line in the picture
LIT = 0.4                                   # a face with less of the sun than this does not look sunlit


class Eye:
    """One room's camera. Points are (east, north, up), the plans' order."""

    def __init__(self, camera):
        if str(R.KIT) not in sys.path:
            sys.path.insert(0, str(R.KIT))
        from ff9mapkit import build
        from ff9mapkit.scene import cam as C
        c = build._resolve_one_camera(None, camera, bool(camera.get("scroll", {}).get("enabled")))
        self.range = tuple(c.range)
        self._px = C.canvas_projector(c, depth=True)
        parts = C.decompose(c)                                  # the engine's axes are (east, up, north)
        e, u, n = parts["R_view"][2]
        self.forward, self.eye = (e, n, u), (parts["C"][0], parts["C"][2], parts["C"][1])
        self.horizon = C.horizon_canvas_y(c)                    # the canvas row of the horizon; below 0 there is no sky

    def at(self, p):
        """(column, row) of a point on the canvas, or None for a point behind the camera."""
        c, r, depth = self._px(p[0], p[2], p[1])
        return (c, r) if depth > 0 else None

    def window(self, feet):
        """(left column, top row) of what the game shows while the walker's feet are at ``feet``."""
        c, r = self.at((feet[0], feet[1], feet[2] + AIM_UP))
        return (min(max(c - WINDOW[0] / 2, 0.0), max(self.range[0] - WINDOW[0], 0.0)),
                min(max(r - WINDOW[1] / 2, 0.0), max(self.range[1] - WINDOW[1], 0.0)))

    def shows(self, p, feet, margin=MARGIN):
        """Whether the game shows the point while the walker stands at ``feet``."""
        at = self.at(p)
        if at is None:
            return False
        left, top = self.window(feet)
        width = min(WINDOW[0], self.range[0])
        return left + margin <= at[0] <= left + width - 1 - margin and top + margin <= at[1] <= top + WINDOW[1] - 1 - margin

    def rows(self, p, high):
        """How many game pixels high a thing ``high`` units tall stands, its foot at ``p``."""
        a, b = self.at(p), self.at((p[0], p[1], p[2] + high))
        return 0.0 if a is None or b is None else abs(a[1] - b[1])

    def turned(self, face, at=None):
        """How squarely a face (a word of ``FACES``) looks at this camera: 1 square on, 0 edge-on, below 0 turned away. ``at`` is where
        the thing stands: an east face near the west end of a wide canvas is seen a little, in the middle of the picture it is a line."""
        along = self.forward
        if at is not None:
            way = [a - p for a, p in zip(at, self.eye)]
            size = math.sqrt(sum(v * v for v in way)) or 1.0
            along = [v / size for v in way]
        return -sum(a * b for a, b in zip(FACES[face], along))


def sun_on(sun, face):
    """The share of the sun's light a face takes, 0 to 1: a floor or a wall under ``sun`` (the way the light travels)."""
    size = math.sqrt(sum(v * v for v in sun))
    return max(0.0, -sum(a * b for a, b in zip(FACES[face], sun)) / size)
