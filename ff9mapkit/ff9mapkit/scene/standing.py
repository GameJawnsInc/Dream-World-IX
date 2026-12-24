"""Where somebody can stand in a room whose floor and camera are at hand: on the floor, clear of its walls, and in the
picture. For whoever puts people into a room that nobody has looked at (:func:`ff9mapkit.hubroom.place_people`)."""
from __future__ import annotations

import math

from . import cam as _cam
from .bgi import BgiWalkmesh
from .paint import HUMAN_HEIGHT

#: Canvas pixels to keep free at either side of the picture, so that a body is in it and not only its middle.
MARGIN = 16
#: Pieces of floor whose heights differ by no more than this are on one level.
LEVEL = 60
_STEP = 40                                           # how fine the search is, in world units


class Room:
    """A floor (:class:`~ff9mapkit.scene.bgi.BgiWalkmesh`) under one camera."""

    def __init__(self, floor: BgiWalkmesh, camera):
        self.floor, self.size = floor, camera.range
        self._project = _cam.canvas_projector(camera, depth=True)
        self._part = {t: n for n, part in enumerate(floor.tri_components()) for t in part}

    def _heights(self, x, z) -> list:
        """The height of every piece of floor over this spot (:meth:`BgiWalkmesh.height_at` knows the first one only)."""
        out, wv = [], self.floor.world_verts()
        for t in self.floor.tris_at(x, z):
            a, b, c = (wv[v] for v in self.floor.tris[t].vtx)
            den = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / den if den else 1.0
            v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / den if den else 0.0
            out.append(u * a[1] + v * b[1] + (1 - u - v) * c[1])
        return out

    def _in_picture(self, x, y, z) -> bool:
        w, h = self.size
        for up in (0, HUMAN_HEIGHT):
            cx, cy, depth = self._project(x, up - y, z)       # the engine turns a floor's heights over before it draws them
            if depth <= 0 or not (MARGIN <= cx <= w - MARGIN and 0 <= cy <= h):
                return False
        return True

    def good(self, x, z) -> bool:
        """Whether somebody can stand here: on one floor only, further from its walls than a walker gets, all of them in
        the picture."""
        there, tris = self._heights(x, z), self.floor.tris_at(x, z)
        if not tris or max(there) - min(there) > LEVEL or len({self._part[t] for t in tris}) > 1:
            return False
        gap = self.floor.distance_to_boundary(x, z)
        return (gap is None or gap >= _cam.COLLISION_RADIUS_W) and self._in_picture(x, there[0], z)

    def on_floor(self, x, z) -> bool:
        return bool(self.floor.tris_at(x, z))

    def together(self, a, b) -> bool:
        """Whether ``b`` is a good spot that one can walk to in a straight line from ``a``, a spot on the floor, and about
        as high. ``a`` itself may be close to a wall."""
        n = max(1, math.ceil(math.dist(a, b) / _STEP))
        way = [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
        return all(self.good(*p) or (self.on_floor(*p) and p != way[-1] and math.dist(a, p) <= _cam.COLLISION_RADIUS_W)
                   for p in way) and abs(self._heights(*a)[0] - self._heights(*b)[0]) <= LEVEL

    def nearest(self, x, z, *, within=1600) -> "list | None":
        """The good spot closest to this one, itself included."""
        for r in range(0, within + 1, _STEP):
            for p in _ring(x, z, r) if r else [[round(x), round(z)]]:
                if self.good(*p):
                    return p
        return None

    def beside(self, x, z, apart, *, least) -> "list | None":
        """A good spot about ``apart`` from this one and never closer than ``least``, that one can walk to: of those at one
        distance the one that is furthest to the side in the picture, so that nobody hides behind the other."""
        def aside(p):
            here, there = (self._project(*q) for q in ((x, -self._heights(x, z)[0], z), (p[0], -self._heights(*p)[0], p[1])))
            return abs(there[0] - here[0])
        for off in range(0, apart, 20):
            for r in dict.fromkeys((apart - off, apart + off)):
                found = [p for p in _ring(x, z, r) if self.good(*p) and self.together((x, z), p)] if r >= least else []
                if found:
                    return max(found, key=aside)
        return None


def _ring(x, z, r) -> list:
    return [[round(x + r * math.cos(k * math.pi / 8)), round(z + r * math.sin(k * math.pi / 8))] for k in range(16)]
