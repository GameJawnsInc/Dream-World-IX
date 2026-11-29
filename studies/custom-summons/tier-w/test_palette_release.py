"""The palette-release cast's reader, on rows it could get wrong -- no install, no game.

`palette_release_verdict.py` turns a probe log into HOLDS / REFUTED / UNDECIDED and a pile of frames into
"the mark shows on these".  Each rule here is fed the case that should flip it.  One test needs the extracted
corpus (the committed spec against the sha the cast script pins) and skips without it.
"""
from __future__ import annotations

import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import palette_release_verdict as V                              # noqa: E402

CLUT = (48, 244)
PAGE = (640, 256)
#: tpage words: tx | ty << 4 | abr << 5 | tp << 7
TP_640_4 = 10 | 1 << 4 | 1 << 5
TP_576_4 = 9 | 1 << 4 | 1 << 5
TP_448_8 = 7 | 1 << 4 | 1 << 7
TP_704_8 = 11 | 1 << 4 | 1 << 7
RECORD = [((448, 256), 8, (0, 248)), ((704, 256), 8, (0, 247))]


def _clut(x: int, y: int) -> int:
    return x // 16 | y << 6


def _row(frame: int, tpage: int, clut: tuple, prims: int = 4, key: str = "K") -> dict:
    return {"frame": frame, "key": key, "src": "S" if tpage < 0 else "P", "prims": prims,
            "u0": 0, "u1": 63, "v0": 0, "v1": 63, "tpage": tpage, "clut": _clut(*clut)}


def _stock() -> list[dict]:
    rows = [_row(f, TP_640_4, CLUT) for f in range(70, 98)]
    rows += [_row(f, TP_448_8, (0, 248)) for f in range(42, 90)]
    rows += [_row(f, TP_704_8, (0, 247)) for f in range(42, 90)]
    rows += [_row(f, -1, (16, 244)) for f in range(57, 79)]
    return rows


def _judge(rows):
    poly, sprt = V.pairs(rows)
    return V.judge(poly, sprt, CLUT, PAGE, 4, RECORD)[0]


def test_the_stock_shape_holds():
    assert _judge(_stock()) == V.HOLDS


def test_a_second_page_through_the_clut_refutes():
    # a model reading the palette: the same CLUT word on another page's polygons
    assert _judge(_stock() + [_row(60, TP_576_4, CLUT)]) == V.REFUTED


def test_the_same_page_at_another_depth_refutes():
    assert _judge(_stock() + [_row(60, 10 | 1 << 4 | 1 << 7, CLUT)]) == V.REFUTED


def test_no_read_at_all_refutes():
    assert _judge([r for r in _stock() if r["tpage"] != TP_640_4]) == V.REFUTED


def test_a_sprite_carrying_the_clut_is_undecided():
    # a sprite row names no page, so it can neither confirm nor refute where the palette is read
    assert _judge(_stock() + [_row(60, -1, CLUT)]) == V.UNDECIDED


def test_a_record_pair_that_was_not_drawn_is_undecided():
    assert _judge([r for r in _stock() if r["tpage"] != TP_704_8]) == V.UNDECIDED


_CORPUS_424 = os.path.join(os.environ.get("FF9_SUMMON_SCRATCH", r"C:\gd\SCRATCH\summon-format"), "ef424.bytes")


@pytest.mark.skipif(not os.path.isfile(_CORPUS_424), reason="no extracted corpus container at %s" % _CORPUS_424)
def test_the_committed_spec_builds_the_container_the_cast_script_pins():
    """`palette_release_cast.py` tells the marked cast from somebody else's override by this sha.  A spec edit
    that moved the build without moving the pin would make the scenario refuse its own staging."""
    import importlib.util

    import reskin as _study                                      # noqa: F401  (puts the kit on sys.path)
    from ff9mapkit.summons import reskin as RSK
    spec_path = os.path.join(_HERE, "odin_palette_release.toml")
    with open(_CORPUS_424, "rb") as fh:
        blob = fh.read()
    b = RSK.build(RSK.load_spec(spec_path), spec_path, blob=blob)
    cast = importlib.util.spec_from_file_location("palette_release_cast", os.path.join(_HERE, "palette_release_cast.py"))
    mod = importlib.util.module_from_spec(cast)
    cast.loader.exec_module(mod)
    assert b.sha_out.startswith(mod.MARK_SHA), (b.sha_out[:12], mod.MARK_SHA)
    # the release (2026-11-28): the same palette builds the same container with the cast's key dropped
    spec = RSK.load_spec(spec_path)
    for t in spec["reskin"]["target"]:
        t.pop("acknowledge_shared", None)
    assert RSK.build(spec, spec_path, blob=blob).sha_out == b.sha_out, "the key no longer decides anything here"
    changed = [i for i in range(len(blob)) if blob[i] != b.patched[i]]
    assert changed and 0xcc8 <= min(changed) and max(changed) < 0xcc8 + 32, "the edit is one 16-entry palette"


def test_the_floor_is_the_controls_own_peak_not_a_black_stage():
    stage = [23000, 24000, 29000, 22000]                         # a cave that is green on every frame
    marked = [23500, 24100, 90000, 168000, 28000]
    floor, shows = V.mark_frames(marked, stage, 921600)
    assert floor == int(V.FLOOR_MARGIN * 29000) and shows == [2, 3]
    # the stock cast against itself shows nothing ...
    assert V.mark_frames(stage, stage, 921600)[1] == []
    # ... and without a control every frame of a lit stage "shows green", which is why the control is the rule
    assert V.mark_frames(stage, None, 921600)[1] == [0, 1, 2, 3]
