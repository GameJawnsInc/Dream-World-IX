"""The VRAM replay (``ff9mapkit.summons.view.vram``): a capture's VRAM log, applied in order from the run's
fill, reaches the run's VRAM on every frame (gate G5b's instrument), on a synthetic prop capture
(``tests/_sfxcast_synth.py``). No DLL, no game byte."""
from __future__ import annotations

import dataclasses
import hashlib
import struct

import pytest

from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.sfxhost import core
from ff9mapkit.summons.view import vram as V
from tests import _sfxcast_synth as SY

_CONTAINER = bytes(range(256)) * 4


def _cap(fill=0):
    rows = SY.orbit_rows(6)
    SY.prims(rows, {i: [(1, b"\x00\x00\x00\x24" + bytes(24))] for i in range(len(rows))})
    res = SY.result(rows)
    res.update(SY.props(rows, container=_CONTAINER))
    res["vram_fill"] = fill
    return CAP.build(res, container_sha256=hashlib.sha256(_CONTAINER).hexdigest(), container_source="s",
                     kit_version="t", container=_CONTAINER)


def test_the_replay_reaches_the_runs_vram_on_every_frame():
    cap = _cap()
    assert V.replay(cap) == cap.vram_sha


def test_dropping_the_moves_diverges_from_the_first_move_on():
    cap = _cap()
    got = V.replay(cap, drop=("move", "dr_move"))
    first = min(op[1] for op in cap.vram_ops if op[3] in ("move", "dr_move"))
    assert got[:first] == cap.vram_sha[:first], "before any move the control cannot differ"
    assert all(a != b for a, b in zip(got[first:], cap.vram_sha[first:])), "and from it on it must"


def test_the_replay_starts_from_the_runs_fill():
    seen = {}
    V.replay(_cap(fill=0x00FF), on_row=lambda row, vram: seen.setdefault(row, bytes(vram.mem)))
    fresh = core.Vram()
    fresh.mem[:] = struct.pack("<H", 0x00FF) * (len(fresh.mem) // 2)
    # (900, 300) is written only by row 1's walk DR_MOVE: before it, the fill shows there
    at = (300 * core.Vram.W + 900) * 2
    assert seen[0][at:at + 2] == b"\xff\x00" and seen[1][at:at + 2] != b"\xff\x00"
    assert seen[0][:2] == fresh.mem[:2]


def test_a_screenshot_is_not_replayed_and_a_store_writes_nothing():
    cap = _cap()
    loud = [op if op[3] != "screenshot" else op[:3] + ("dr_move",) + op[4:] for op in cap.vram_ops]
    assert V.replay(dataclasses.replace(cap, vram_ops=loud)) != cap.vram_sha, \
        "executing the skipped screenshot would change VRAM -- so the replay really skips it"
    no_store = [op for op in cap.vram_ops if op[3] != "store"]
    assert V.replay(dataclasses.replace(cap, vram_ops=no_store)) == cap.vram_sha


def test_a_log_the_capture_cannot_replay_is_refused():
    cap = _cap()
    with pytest.raises(V.ReplayError, match="without props"):
        V.replay(dataclasses.replace(cap, vram_ops=None))
    with pytest.raises(V.ReplayError, match="neither a container offset nor an upload"):
        V.replay(dataclasses.replace(cap, uploads=[]))
    back = sorted(cap.vram_ops)
    back[-1] = back[-1][:1] + (0,) + back[-1][2:]                     # the last op claims row 0, after row 2's
    with pytest.raises(V.ReplayError, match="goes back"):
        V.replay(dataclasses.replace(cap, vram_ops=back))
    with pytest.raises(V.ReplayError, match="whose source holds"):
        V.replay(dataclasses.replace(cap, container=_CONTAINER[:20]))


def test_the_log_replays_in_its_own_order_whatever_order_it_is_stored_in():
    cap = _cap()
    assert V.replay(dataclasses.replace(cap, vram_ops=list(reversed(cap.vram_ops)))) == cap.vram_sha


def test_a_write_with_no_size_writes_nothing_and_needs_no_bytes():
    cap = _cap()
    ops = sorted(cap.vram_ops)
    at = next(i for i, op in enumerate(ops) if op[1] == 1)        # row 1's first write
    extra = [(0, 1, "update", "load", (0, 0, 0, 4, 0, 0), -1, -1),
             (0, 1, "update", "load", (0, 0, 4, 0, 0, 0), -1, -1),
             (0, 1, "update", "move", (0, 0, -1, 4, 8, 8), -1, -1)]
    ops = [(i,) + op[1:] for i, op in enumerate(ops[:at] + extra + ops[at:])]
    assert V.replay(dataclasses.replace(cap, vram_ops=ops)) == cap.vram_sha
    # control: the same load WITH a size needs its bytes
    ops[at] = ops[at][:4] + ((0, 0, 1, 4, 0, 0),) + ops[at][5:]
    with pytest.raises(V.ReplayError, match="neither a container offset nor an upload"):
        V.replay(dataclasses.replace(cap, vram_ops=ops))


def test_a_write_past_the_last_row_is_refused():
    cap = _cap()
    ops = sorted(cap.vram_ops) + [(99, len(cap.camera), "update", "store", (0, 0, 1, 1, 0, 0), -1, -1)]
    with pytest.raises(V.ReplayError, match="past the capture's last"):
        V.replay(dataclasses.replace(cap, vram_ops=ops))
