"""THE MEMORIA PORT (``ff9mapkit.summons.view.look``) against the study's own port (``raster.FrameBuilder``, imported by
path through ``gate_look.Walk``) on randomised synthetic prim streams -- no game byte.

The kit's :func:`look.drawn_classes` (THE DRAWN-CLASS LAW: Memoria's mesh batching, THE WALK STATE) must give every
polygon prim the class raster's FrameBuilder batches it into, on streams mixing every prim family SFXRender.Add
handles (polygons with their semi / raw bits and random pages / CLUTs / abr, blur and point quads, lines, tiles,
sprites, DR_TPAGE / DR_AREA / DR_OFFSET / DR_MOVE) over several frames; and ``look.play_settings`` must equal
``raster.play_settings`` on every id of Memoria's table. Run apart from the kit's summon tests.
"""
from __future__ import annotations

import random
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("numpy")

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study tests silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.summons.view import look as L
from ff9mapkit.summons.view import props as P

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_look as GL

R = GL.R

#: words per prim family the stream draws from: code & 0xFC -> body words (raster reads no further)
_WORDS = {0x20: 4, 0x24: 7, 0x28: 5, 0x2C: 9, 0x30: 6, 0x34: 9, 0x38: 8, 0x3C: 12, 0x40: 3, 0x44: 9, 0x48: 12,
          0x4C: 9, 0x50: 4, 0x60: 3, 0x64: 4, 0x68: 2, 0x70: 2, 0x74: 3, 0x78: 2, 0x7C: 3}
#: the tpage / CLUT words of the textured layouts (raster's and Memoria's: word 2's high half the CLUT)
_TPW = {0x24: 4, 0x2C: 4, 0x34: 5, 0x3C: 5, 0x44: 4, 0x48: 5, 0x4C: 4}


def _prim(rnd: random.Random) -> bytes:
    r = rnd.random()
    if r < 0.08:
        return struct.pack("<I", 0xE1 << 24 | rnd.randrange(0x200))               # DR_TPAGE: page, abr, depth
    if r < 0.10:
        return struct.pack("<II", 0xE4 << 24, rnd.choice((0, 256 << 16 | 384)))   # DR_AREA begin / end
    if r < 0.11:
        return struct.pack("<II", 0xE5 << 24, rnd.randrange(1 << 20))             # DR_OFFSET
    if r < 0.12:
        return struct.pack("<IIII", 0xE7 << 24, 400 << 16, 8 << 16 | 8, 600 << 16)  # DR_MOVE
    base = rnd.choice(sorted(_WORDS))
    code = base | rnd.randrange(4)
    w = [rnd.randrange(1 << 32) for _ in range(_WORDS[base])]
    w[0] = (w[0] & 0xFFFFFF) | code << 24
    pages = (rnd.choice((8, 9)), rnd.choice((0, 1)))                              # few pages and CLUTs: batching
    if base in _TPW:
        w[2] = (w[2] & 0xFFFF) | rnd.choice((0x7800, 0x7801, 0x7802)) << 16
        tp = pages[0] | rnd.randrange(4) << 5 | rnd.randrange(3) << 7
        w[_TPW[base]] = (w[_TPW[base]] & 0xFFFF) | tp << 16
    elif base in (0x64, 0x74, 0x7C):
        w[2] = (w[2] & 0xFFFF) | rnd.choice((0x7800, 0x7801)) << 16
    return struct.pack(f"<{len(w)}I", *w)


def _stream(seed: int, rows: int = 6, per_row: int = 48):
    rnd = random.Random(seed)
    prims = [(r, rnd.randrange(64), _prim(rnd)) for r in range(rows) for _ in range(rnd.randrange(per_row // 2, per_row))]
    return SimpleNamespace(prims=prims, camera=[{"frame": r + 1} for r in range(rows)])


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("effect", (211, 227, 381, L.EF_STOP))
def test_the_kits_drawn_class_is_framebuilders_on_random_streams(seed, effect):
    cap = _stream(seed)
    walk = GL.Walk(cap, effect)
    assert walk.faults == 0, "no frame overflows Memoria's batch here"
    got, guards = L.drawn_classes(cap, effect)
    poly = [i for i, (_r, _o, b) in enumerate(cap.prims) if (b[3] & 0xFC) in P.PACKET_XY]
    assert set(got) == set(poly) and poly
    for i in poly:
        k = got[i]
        want = walk.drawn[i]
        if effect == L.EF_STOP and want[1] == "ADD" and k.blend == "SUB":
            # Stop's black sprite: SFXMesh.Setup draws key 0xD78000 through SFX_SUB_GT (SFXMesh.cs:87-88); raster's
            # Mesh.shader holds it, the Walk reads the key's blend bits
            assert R.Mesh(0xD78000, 2, 0, L.EF_STOP, 0, 0).shader == 2
            continue
        assert (k.textured, k.blend, k.alpha) == want, (seed, i, cap.prims[i][2][3])
    assert guards["overflow_rows"] == 0


def test_the_kits_settings_are_raster_s_on_every_id_of_memorias_table():
    assert all(L.play_settings(i) == R.play_settings(i) for i in range(L.PLAY_PARAM_LEN))
    assert {i: v & L.PLAY_BITS for i, v in L.PLAY_PARAM.items() if v & L.PLAY_BITS} == R.PLAY_PARAM
    # past the table SFX.Play plays Fire__Multi (SFX.cs:1939-1940); raster's port reads the default there
    assert L.play_settings(511) == L.play_settings(L.FIRE_MULTI) != R.play_settings(511)
    assert L.COLOR_DATA == R.COLOR_DATA and L.ABR_ALPHA == R.ABR_ALPHA and L.MESH_MAX == R.MESH_MAX
