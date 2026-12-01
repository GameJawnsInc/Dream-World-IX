r"""THE VRAM LOG -- every write the run makes to VRAM, in order, tagged with its frame row and phase.

The viewing plan's prop rung (R5) decodes a prop's texels from VRAM as it stood when the prop was drawn,
so the capture must hold every write: the program's LOAD_IMAGE / MOVE_IMAGE requests (and the STORE_IMAGE
reads, which a later LOAD of the stored bytes depends on) through the host callback, and the ``DR_MOVE``
primitives the frame loop itself executes on the host's VRAM during the walk. :func:`replay` (in
``summons.view.vram``) applies them to a fresh VRAM in ``seq`` order and must reproduce the run's VRAM on
every frame (gate G5b).

``core.Host`` is a verbatim carry of the study host (fenced), so the recording lives here, in a subclass:
it lets the carried ``_dispatch`` do the work first, then logs what it did -- the precedent is the study's
own ``raster.RasterHost``. A LOAD's source bytes are copied inside the callback, the one moment the plugin's
buffer is valid.

Each entry is ``(seq, row, phase, kind, args, data)``:

* ``seq`` -- one counter for callbacks and walk moves alike: the replay order;
* ``row`` -- the frame row (the stepper's ``n``), or -1 during init and ``SFX_Play``: never the plugin's
  frameIndex, which the last, repeated row shares with the one before it;
* ``phase`` -- where in the run it happened: :data:`PHASES` (the stepper sets it before each call);
* ``kind`` / ``args`` -- :data:`KINDS`; ``(x, y, w, h, 0, 0)`` for load and store, ``(sx, sy, w, h, dx, dy)``
  for the moves (``screenshot`` is a ``DR_MOVE`` whose source is the screen area: the loop does not execute
  it, and the replay must not either);
* ``data`` -- a load's bytes (``w*h*2``), else None.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from . import core

__all__ = ["PHASES", "KINDS", "RecordingHost"]

#: where a write happened: init (InitSystem / InitBattle), play (SFX_Play + the start signal), and per tick
#: update / late / walk (BeginRender, the GetPrim loop and its DR_MOVEs) / camera (SFX_UpdateCamera)
PHASES = ("init", "play", "update", "late", "walk", "camera")
KINDS = ("load", "store", "move", "dr_move", "screenshot")

Entry = Tuple[int, int, str, str, tuple, Optional[bytes]]


class RecordingHost(core.Host):
    """``core.Host`` that also logs every VRAM write with its order, frame row and phase."""

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self.phase = "init"
        self.row = -1
        self.log: List[Entry] = []

    def _note(self, kind: str, args: tuple, data: Optional[bytes] = None) -> None:
        self.log.append((len(self.log), self.row, self.phase, kind, tuple(int(v) for v in args), data))

    def _dispatch(self, full: int, a0: int, a1: int, a2: int, a3: int, p: int) -> int:
        code = (full >> 24) & 0xFF
        before = len(self.vram_ops)
        r = super()._dispatch(full, a0, a1, a2, a3, p)          # the carried host first, exactly as unrecorded
        if code in (100, 101, 102) and len(self.vram_ops) > before:
            _frame, kind, args = self.vram_ops[-1]
            if kind == "move":
                self._note("move", args)
            else:
                # the plugin's buffer is still valid inside the callback, and the host only read it
                data = self._get(p, a2 * a3 * 2) if kind == "load" and a2 > 0 and a3 > 0 else None
                self._note(kind, tuple(args) + (0, 0), data)
        return r

    def walk_move(self, rx: int, ry: int, w: int, h: int, dx: int, dy: int, executed: bool) -> None:
        """The frame loop executed (or, for a screen-area source, skipped) a ``DR_MOVE``."""
        self._note("dr_move" if executed else "screenshot", (rx, ry, w, h, dx, dy))
