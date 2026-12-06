"""Which way is up on screen.

A facing byte, a compass point and the Inspector's room map are WORLD directions: north is +z, south is
-z. "South faces the viewer" is true only on a camera that is not turned, and real fields ship cameras
turned by up to 169 degrees -- so on those, a form that says "0 = south (toward the camera)" is wrong
about the one thing the author is trying to get right.

This module MEASURES the mapping instead of assuming it: two short world steps, east and north, are
pushed through the build's own projection (``scene.cam.canvas_projector`` -- the function the build
places every actor with), and where they land on the picture is the whole answer. It works the same for
a camera the kit made and one borrowed from a real field.

Pure and Qt-free. The offline layout probe (``tools/field_layout_probe.py``) prints the same fact in its
COMPASS table, found by sampling 3600 directions; ``tests/test_screenframe.py`` holds the two together.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

STEP = 100.0             # world units either side of the spot the mapping is measured at

# clockwise from straight up, the way a bearing runs
SCREEN_WORDS = ("up", "up-right", "right", "down-right", "down", "down-left", "left", "up-left")
WORLD_WORDS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def _eighth(deg) -> int:
    return int((float(deg) % 360.0 + 22.5) // 45.0) % 8


def screen_word(deg) -> str:
    """A screen bearing (0 = up, 90 = right) to the nearest of eight words."""
    return SCREEN_WORDS[_eighth(deg)]


def world_word(deg) -> str:
    """A world bearing (0 = north, 90 = east) to the nearest of eight words."""
    return WORLD_WORDS[_eighth(deg)]


def facing_vector(face) -> tuple:
    """A facing byte -> the unit world ``(dx, dz)`` it looks along. 0 = south (-z), 64 = west,
    128 = north, 192 = east: the game's own compass. (``fieldrefs.facing_vector`` is this function.)"""
    a = (int(face) % 256) / 256.0 * 2.0 * math.pi
    return (-math.sin(a), -math.cos(a))


def facing_bearing(face) -> float:
    """A facing byte as a WORLD bearing in degrees: 0 = north, 90 = east, 180 = south, 270 = west."""
    return (180.0 + (int(face) % 256) * 360.0 / 256.0) % 360.0


def facing_from_bearing(deg, step=1) -> int:
    """The facing byte nearest a world bearing, rounded to a multiple of ``step`` (16 gives the
    sixteen points a dial snaps to). The inverse of :func:`facing_bearing`."""
    raw = ((float(deg) - 180.0) % 360.0) * 256.0 / 360.0
    step = max(1, int(step))
    return int(round(raw / step) * step) % 256


@dataclass(frozen=True)
class ScreenFrame:
    """How directions on the floor land on the picture, at one spot, through one camera.

    ``east`` and ``north`` are picture vectors (x to the right, y DOWN -- pixels) for one world unit
    of +x and of +z. Everything else is derived from those four numbers."""
    east: tuple
    north: tuple
    cameras: int = 1         # how many cameras the field has; this frame is the FIRST one's

    def on_screen(self, dx, dz) -> tuple:
        """The picture vector ``(right, down)`` of a world step ``(dx, dz)``."""
        return (dx * self.east[0] + dz * self.north[0], dx * self.east[1] + dz * self.north[1])

    def bearing(self, dx, dz):
        """Where a world direction points ON SCREEN, in degrees: 0 = up, 90 = right, 180 = down,
        270 = left. None for a direction with no length on the picture."""
        sx, sy = self.on_screen(dx, dz)
        if math.hypot(sx, sy) < 1e-12:
            return None
        return math.degrees(math.atan2(sx, -sy)) % 360.0

    def facing_bearing(self, face):
        """:meth:`bearing` of a facing byte."""
        return self.bearing(*facing_vector(face))

    def up_world(self):
        """The unit world ``(dx, dz)`` that is STRAIGHT UP on screen, or None when the floor is seen
        edge-on (no direction on it runs up the picture)."""
        det = self.east[0] * self.north[1] - self.north[0] * self.east[1]
        if abs(det) < 1e-12:
            return None
        dx, dz = self.north[0] / det, -self.east[0] / det      # J^-1 applied to (0, -1)
        n = math.hypot(dx, dz)
        if n < 1e-12:
            return None
        return (dx / n, dz / n)

    def up_bearing(self):
        """The WORLD bearing that is straight up on screen: 0 = north, 90 = east. None as above."""
        up = self.up_world()
        if up is None:
            return None
        return math.degrees(math.atan2(up[0], up[1])) % 360.0

    def turn(self):
        """How far up-screen is turned off north, in degrees, -180..180 (positive = toward east)."""
        b = self.up_bearing()
        if b is None:
            return None
        return b - 360.0 if b > 180.0 else b

    def turned(self) -> bool:
        """Is "north is up on screen" wrong here, to the nearest of the eight words? That is the
        test for SAYING so: a sentence that reads "up on screen is north" tells nobody anything.
        False too for a floor seen edge-on, where nothing is up."""
        w = self.up_word()
        return w is not None and w != "north"

    def up_word(self):
        """The world direction that is up on screen, in words -- or None."""
        b = self.up_bearing()
        return None if b is None else world_word(b)

    def facing_word(self, face):
        """Where a facing byte looks ON SCREEN, in words (``"down-left"``) -- or None."""
        b = self.facing_bearing(face)
        return None if b is None else screen_word(b)


def frame_at(cam, x=0.0, z=0.0, cameras=1):
    """The :class:`ScreenFrame` of ``cam`` at the floor spot ``(x, z)`` -- or None when the projection
    gives no usable answer there (a spot at the camera's own plane).

    Measured by central differences over :data:`STEP` either side, at floor height 0. Perspective
    bends the mapping across a room, so WHERE matters -- which is why the Workspace asks through
    :func:`field_frame`, not here."""
    from ..scene import cam as _cam
    try:
        f = _cam.canvas_projector(cam, depth=True)
        x, z = float(x), float(z)
        e0, e1 = f(x - STEP, 0.0, z), f(x + STEP, 0.0, z)
        n0, n1 = f(x, 0.0, z - STEP), f(x, 0.0, z + STEP)
    except (ZeroDivisionError, TypeError, ValueError, AttributeError, IndexError):
        return None
    # A spot BEHIND the camera's plane comes back mirrored (the projection divides by |depth|), and a
    # mirrored answer would name the opposite of every direction with a straight face. No answer, then.
    if not all(p[2] > 0.0 for p in (e0, e1, n0, n1)):
        return None
    k = 2.0 * STEP
    east = ((e1[0] - e0[0]) / k, (e1[1] - e0[1]) / k)
    north = ((n1[0] - n0[0]) / k, (n1[1] - n0[1]) / k)
    if not all(math.isfinite(v) for v in east + north):
        return None
    return ScreenFrame(east, north, int(cameras))


def axis_spot(cam, x=0.0, z=0.0, rounds=8):
    """The floor spot nearest ``(x, z)`` that lies under the picture's VERTICAL CENTRE LINE, or None.

    Perspective leans every direction on the floor toward the vanishing point: at the side of a plain,
    unturned room "straight up on screen" is 13 degrees off north (measured), and a compass turned by
    that would hand out 9 where the author meant 0. Under the centre line the lean is exactly zero, so
    the frame there is the CAMERA's turn and nothing else -- it equals the heading read off the
    camera's own matrix to a hundredth of a degree, on every camera tried.

    Found by walking along the world direction that is straight RIGHT on screen until the spot's
    picture x is the picture's centre; two rounds settle it."""
    from ..scene import cam as _cam
    try:
        f = _cam.canvas_projector(cam)
        centre = cam.centerOffset[0] + cam.range[0] / 2.0
        x, z = float(x), float(z)
        for _ in range(int(rounds)):
            fr = frame_at(cam, x, z)
            if fr is None:
                return None
            det = fr.east[0] * fr.north[1] - fr.north[0] * fr.east[1]
            if abs(det) < 1e-12:
                return None
            off = centre - f(x, 0.0, z)[0]
            x += fr.north[1] / det * off                # J^-1 applied to (1, 0), times the px to go
            z += -fr.east[1] / det * off
            if abs(off) < 0.01:
                return (x, z)
    except (ZeroDivisionError, TypeError, ValueError, AttributeError, IndexError):
        return None
    return None


def field_frame(cam, near=None, cameras=1):
    """THE frame of a field: :func:`frame_at` under the picture's centre line, at the spot of it
    nearest ``near`` (world ``(x, z)`` -- the middle of the room; the origin without one). One frame
    for the whole field, so every row's compass is turned the same and a plain room hands out round
    numbers. Falls back to the frame AT ``near`` if the centre line cannot be reached from there,
    and to None when there is no usable answer at all."""
    x, z = (float(near[0]), float(near[1])) if near is not None else (0.0, 0.0)
    spot = axis_spot(cam, x, z)
    fr = frame_at(cam, spot[0], spot[1], cameras) if spot is not None else None
    return fr if fr is not None else frame_at(cam, x, z, cameras)


def field_cameras(data, base_dir) -> list:
    """The cameras of a field, resolved the way the BUILD resolves them (``build.resolve_cameras``:
    a ``[camera]`` the kit synthesizes from pitch/yaw/distance, or one borrowed from a ``.bgx`` beside
    the field or in the extract cache). ``[]`` when there is none this machine can read -- a field
    with no ``[camera]``, a borrowed file that is not here, a half-typed table. Never a guess: the
    caller then says nothing about the screen.

    Only the ``camera`` table is handed over, so nothing else in a half-edited field can fail it."""
    if not isinstance(data, dict) or not data.get("camera"):
        return []
    try:
        import copy
        from .. import build as _build
        project = _build.FieldProject({"camera": copy.deepcopy(data["camera"])}, _as_path(base_dir))
        return list(_build.resolve_cameras(project))
    except Exception:                                   # noqa: BLE001 -- unknown, never a broken card
        return []


def _as_path(p):
    from pathlib import Path
    return Path(p)


def camera_signature(data, base_dir) -> tuple:
    """What :func:`field_cameras` depends on, for a cache: the camera table as typed, and the
    modification time of every file it borrows (a re-extracted camera is picked up)."""
    cam = data.get("camera") if isinstance(data, dict) else None
    rows = cam if isinstance(cam, list) else ([cam] if isinstance(cam, dict) else [])
    stamps = []
    for c in rows:
        ref = c.get("borrow") if isinstance(c, dict) else None
        if ref:
            try:
                stamps.append((str(ref), (_as_path(base_dir) / str(ref)).stat().st_mtime))
            except OSError:
                stamps.append((str(ref), None))
    return (repr(cam), tuple(stamps))
