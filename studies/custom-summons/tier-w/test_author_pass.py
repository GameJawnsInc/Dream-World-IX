"""The author's-pass acceptance board (`author_pass_gates.py`), and proof that it can fail.

The board needs the install: it re-exports Ramuh's art, stamps it, and rebuilds the cast container
by both routes.  Without an install it skips.  The gate table itself is checked on a forged
measurement with no install at all, because a board that cannot say FAIL is not a board.
"""
from __future__ import annotations

import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import author_pass_gates as G                                    # noqa: E402


def _has_install() -> bool:
    try:
        from ff9mapkit import config
        return bool(config.find_game_path(None))
    except Exception:
        return False


needs_install = pytest.mark.skipif(not _has_install(), reason="no FF9 install resolvable")

#: a measurement every gate passes -- the numbers of the record, typed once
GOOD = {
    "stock": G.STOCK_SHA, "recolour": G.RECOLOUR_SHA, "reskin": G.RESKIN_SHA, "reskin_ok": True,
    "reskin_failing": [], "alone": G.CAMERA_ALONE_SHA, "riding": G.CAST_SHA,
    "composed": G.CAST_SHA, "declined": G.CAMERA_ALONE_SHA, "composed_flag": True,
    "riding_flag": False, "composed_guard_sha": G.STOCK_SHA, "composed_pin": G.STOCK_SHA,
    "riding_pin": G.RESKIN_SHA, "base_changed": 18357, "camera_changed": 3,
    "differ_from_stock": 18360, "same_bytes": True,
    "as_run": G.RESKIN_SHA, "as_run_ok": True, "as_run_from": "ab" * 32,
    "as_run_note": "art.manifest.json records ANOTHER container (sha256 %s), neither stock nor this "
                   "build's composition base -- ACCEPTED ON THE PAGE'S OWN EVIDENCE" % ("ab" * 8),
}


def _failed(m: dict) -> set:
    return {gid for gid, _title, ok, _detail in G.gates(m) if not ok}


def test_the_gate_table_passes_the_record_and_fails_each_way_it_should():
    assert _failed(GOOD) == set()
    assert _failed(dict(GOOD, stock="00" * 32)) == {"A1"}
    assert _failed(dict(GOOD, reskin="00" * 32)) == {"A2"}
    assert _failed(dict(GOOD, reskin_ok=False, reskin_failing=["x: y"])) == {"A2"}
    assert _failed(dict(GOOD, riding="00" * 32)) == {"A3"}
    # the composed route building something else, or building it while still pinned to a BUILD
    assert _failed(dict(GOOD, composed="00" * 32)) == {"A4"}
    assert _failed(dict(GOOD, composed_pin=G.RESKIN_SHA)) == {"A4"}
    assert _failed(dict(GOOD, same_bytes=False)) == {"A4"}
    assert _failed(dict(GOOD, composed_flag=False)) == {"A4"}
    assert _failed(dict(GOOD, differ_from_stock=18361)) == {"A5"}
    # the falsifier inverted: a "declined" build that is still the composed container
    assert _failed(dict(GOOD, declined=G.CAST_SHA)) == {"A6"}
    # the art guard: another reskin, a failing self-check, art that in fact came out of the recolour
    # alone (the OLD rule would pass that, so it proves nothing), and an acceptance that does not say so
    assert _failed(dict(GOOD, as_run="00" * 32)) == {"A7"}
    assert _failed(dict(GOOD, as_run_ok=False)) == {"A7"}
    assert _failed(dict(GOOD, as_run_from=G.RECOLOUR_SHA)) == {"A7"}
    assert _failed(dict(GOOD, as_run_note="art.manifest.json stock_sha256 MATCHES")) == {"A7"}


def test_the_cast_scenario_pins_the_container_the_board_builds():
    assert G.CAST_SHA.startswith(G._cast_pin())


@needs_install
def test_the_committed_ramuh_specs_build_the_cast_container_by_both_routes(tmp_path):
    """Fresh export, fresh stamps, both routes: the hand-pinned one and `compose = true`."""
    try:
        import PIL  # noqa: F401
    except Exception:                                            # pragma: no cover
        pytest.skip("Pillow not importable")
    m = G.rebuild(tmp_path)
    rows = G.gates(m)
    assert all(ok for _g, _t, ok, _d in rows), [r for r in rows if not r[2]]
    assert m["composed"] == m["riding"] == G.CAST_SHA
