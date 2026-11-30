"""The kit retime's study boards, on synthetic inputs: the cast scorer can pass and can fail, and the
engine board's comparison finds the frames a retime moved.

    py -m pytest studies/custom-summons/tier-w/test_retime_kit.py -q

No install, no corpus, no game: every log and frame table here is written by the test.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _HERE / ("%s.py" % name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = _load("retime_kit_cast_score")


# ---------------------------------------------------------------- the cast scorer
def _h_track(changes, last):
    """``{frame: H}`` from ``[(frame, H), ...]`` changes, frames 1..last, starting at the battle's 300."""
    out, h = {}, 300
    at = dict(changes)
    for f in range(1, last + 1):
        h = at.get(f, h)
        out[f] = h
    return out


STOCK = [(58, 256), (153, 415), (302, 512), (529, 490)]


def _shift(changes, n, cut=81):
    return [(f + n if f >= cut else f, h) for f, h in changes]


def _write_log(path: Path, track: dict) -> Path:
    with open(path, "w", encoding="utf-8") as fh:
        for f, h in sorted(track.items()):
            words = ",".join("0" for _ in range(12))
            fh.write("PSXCAM,%d,%d,%s,160,120,%d,00000000\n" % (S.EFFECT, f, words, h))
    return path


def _write_csv(path: Path, track: dict) -> Path:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "frame", "H"])
        for f, h in sorted(track.items()):
            w.writerow([f - 1, f, h])
    return path


def _score(tmp_path, cast_changes, n=-12):
    stock = _h_track(STOCK, 561)
    pred = _h_track(_shift(STOCK, n), 561 + n)
    cast = _h_track(cast_changes, 561 + n)
    return S.score(_write_log(tmp_path / "stock.log", stock), _write_log(tmp_path / "edit.log", cast),
                   S.headless(_write_csv(tmp_path / "hs.csv", stock)),
                   S.headless(_write_csv(tmp_path / "he.csv", pred)), n)


def test_a_cast_that_lands_on_the_prediction_passes_every_check(tmp_path):
    rows = _score(tmp_path, _shift(STOCK, -12))
    assert [r[0] for r in rows] == ["K1", "K2", "K3", "K4"]
    assert all(r[2] for r in rows), rows


def test_the_stock_cast_handed_in_as_the_edit_fails_k2_k3_and_k4(tmp_path):
    rows = {r[0]: r[2] for r in _score(tmp_path, STOCK)}
    assert rows == {"K1": True, "K2": False, "K3": False, "K4": False}


def test_a_cast_that_moved_the_camera_by_the_wrong_amount_fails(tmp_path):
    rows = {r[0]: r[2] for r in _score(tmp_path, _shift(STOCK, -11))}
    assert not rows["K2"] and not rows["K3"]


def test_the_battle_cameras_own_frames_are_not_held_to_the_engine(tmp_path):
    """Before the effect's first install and after its hand-back the log holds the battle camera's
    H = 300, which the engine run (no battle camera) does not have.  Those frames are not scored."""
    track = _h_track(STOCK, 561)
    pred = dict(track)
    for f in range(1, 58):
        pred[f] = 512                      # what the host reports before the effect's camera
    assert S.effect_frames(track, pred)[0] == 58


# ---------------------------------------------------------------- the engine board's comparison
def _board():
    """The engine board, imported without its heavy dependencies (it imports the kit and the host
    lazily enough that the comparison helpers stand alone)."""
    sys.path.insert(0, str(_HERE.parent / "headless"))
    sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))
    return _load("retime_kit_headless")


def _rows(cols):
    keys = ("H", "active", "bones", "creature", "root", "M", "prims")
    return [dict(zip(keys, c)) for c in cols]


def test_shifted_from_finds_where_the_retimed_run_becomes_stock_n_frames_later():
    B = _board()
    stock = _rows([(str(h),) * 7 for h in (1, 2, 3, 4, 5, 6)])
    # +2: the same first two frames, two new frames, then stock frames 3..6 shifted by 2
    retimed = _rows([(str(h),) * 7 for h in (1, 2, 9, 9, 3, 4, 5, 6)])
    assert B.first_difference(stock, retimed) == 2
    assert B.shifted_from(stock, retimed, 2) == 2


def test_shifted_from_says_none_when_the_tail_never_matches():
    B = _board()
    stock = _rows([(str(h),) * 7 for h in (1, 2, 3, 4)])
    retimed = _rows([(str(h),) * 7 for h in (1, 2, 9, 9, 9, 7)])
    assert B.shifted_from(stock, retimed, 2) is None


def test_the_root_is_compared_only_where_the_creature_is_a_pose(tmp_path):
    """Recycled memory in the bone block after the creature has left is not choreography."""
    B = _board()
    p = tmp_path / "f.csv"
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "frame", "prims", "active", "bones", "t0", "M", "H", "OFX", "OFY", "cam"])
        w.writerow([0, 1, 5, 1, "True", "(1  2  3)", "(0)", 256, 160, 120, "True"])
        w.writerow([1, 2, 5, 1, "True", "(-520093129  63612732  1980040969)", "(0)", 256, 160, 120,
                    "True"])
    rows = B._rows(p)
    assert rows[0]["creature"] == "True" and rows[0]["root"] == "(1  2  3)"
    assert rows[1]["creature"] == "False" and rows[1]["root"] == ""
