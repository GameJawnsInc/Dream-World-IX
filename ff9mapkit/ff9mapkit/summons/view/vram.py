r"""THE VRAM REPLAY -- the run's VRAM, rebuilt frame by frame from a capture's log, with no DLL.

A capture made with props (``sfxhost.capture`` minor 2) holds every write the run made to VRAM, in order
(``vram_ops``: the program's LOAD_IMAGE / MOVE_IMAGE requests through the host callback, and the
``DR_MOVE`` primitives the frame loop executes during the walk), and the sha256 of the run's VRAM at the
end of every tick (``vram_sha``). :func:`replay` starts a fresh ``sfxhost.core.Vram`` from the run's fill
and applies the log, tick by tick, the way the run did:

* ``load`` -- the bytes are the container's at the recorded offset, or the recorded upload; a load with no
  width or height writes nothing (the host's own rule);
* ``move`` -- a MOVE_IMAGE request, only with a positive width and height (the host's own rule);
* ``dr_move`` -- an executed walk ``DR_MOVE``;
* ``store`` -- a read: nothing to replay;
* ``screenshot`` -- a ``DR_MOVE`` whose source is the screen area: the run did not execute it either.

Gate G5b holds the replay's sha equal to the run's on every frame; its control drops the moves. This is the
VRAM the host modelled, which is what a texel decode reads (the prop rung's R5c) -- not a claim about what
Memoria's renderer shows (its stale-decode law and screen targets are the raster rung's, R6).
"""
from __future__ import annotations

import hashlib
import struct
from typing import Callable, Iterable, List, Optional

from ...sfxhost import core

__all__ = ["ReplayError", "replay"]


class ReplayError(ValueError):
    """A capture without a VRAM log, or one whose log names bytes it does not hold."""


def _load_bytes(cap, src: int, up: int, n: int) -> bytes:
    if src >= 0:
        if cap.container is None:
            raise ReplayError("a load from the container, but the capture embeds none")
        data = cap.container[src:src + n]
    elif 0 <= up < len(cap.uploads):
        data = cap.uploads[up]
    else:
        raise ReplayError("a load with neither a container offset nor an upload")
    if len(data) != n:
        raise ReplayError("a load of %d bytes whose source holds %d" % (n, len(data)))
    return data


def _apply(vram: core.Vram, cap, op: tuple, drop: Iterable[str]) -> None:
    _seq, _row, _phase, kind, args, src, up = op
    if kind in drop:
        return
    x, y, w, h, dx, dy = args
    if kind == "load":
        if w > 0 and h > 0:
            vram.load(x, y, w, h, _load_bytes(cap, src, up, 2 * w * h))
    elif kind == "move":
        if w > 0 and h > 0:
            vram.move(x, y, w, h, dx, dy)
    elif kind == "dr_move":
        vram.move(x, y, w, h, dx, dy)


def replay(cap, *, drop: Iterable[str] = (), on_row: Optional[Callable[[int, core.Vram], None]] = None) -> List[bytes]:
    """Replay ``cap``'s VRAM log -> the sha256 of the replayed VRAM at the end of each camera row. ``drop``
    names op kinds to leave out (a gate's control); ``on_row(row, vram)`` sees the VRAM after each row's
    writes (a decode at a draw's frame reads it there)."""
    if cap.vram_ops is None:
        raise ReplayError("the capture was made without props: it holds no VRAM log")
    drop = tuple(drop)
    vram = core.Vram()
    fill = cap.manifest.get("vram_fill", 0)                      # a halfword: capture.read checked it
    if fill:
        vram.mem[:] = struct.pack("<H", fill) * (len(vram.mem) // 2)
    ops = sorted(cap.vram_ops, key=lambda op: op[0])
    k = 0
    while k < len(ops) and ops[k][1] < 0:                       # init and Play
        _apply(vram, cap, ops[k], drop)
        k += 1
    out = []
    for row in range(len(cap.camera)):
        while k < len(ops) and ops[k][1] == row:
            _apply(vram, cap, ops[k], drop)
            k += 1
        if k < len(ops) and ops[k][1] < row:
            raise ReplayError("the VRAM log goes back to row %d after row %d" % (ops[k][1], row))
        if on_row is not None:
            on_row(row, vram)
        out.append(hashlib.sha256(vram.mem).digest())
    if k != len(ops):
        raise ReplayError("the VRAM log names rows past the capture's last (%d)" % ops[k][1])
    return out
