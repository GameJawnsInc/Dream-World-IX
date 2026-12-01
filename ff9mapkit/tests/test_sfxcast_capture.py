"""The capture file (``ff9mapkit.sfxhost.capture``): round trip, determinism, the schema refusals, damaged
files, reuse, and the camera self-check, on synthetic runs (``tests/_sfxcast_synth.py``). No DLL, no game byte."""
from __future__ import annotations

import json
import zipfile

import pytest

from ff9mapkit.sfxhost import capture as CAP
from tests import _sfxcast_synth as SY


def _cap(rows=None, **kw):
    return CAP.build(SY.result(rows if rows is not None else SY.orbit_rows()), container_sha256="ab" * 32,
                     container_source="synthetic", kit_version="test", **kw)


def test_a_capture_round_trips(tmp_path):
    cap = _cap()
    p = CAP.write(cap, tmp_path / "x.ff9cast")
    back = CAP.read(p)
    assert back.manifest == json.loads(json.dumps(cap.manifest))
    assert len(back.camera) == len(cap.camera) == 41
    for a, b in zip(back.camera, cap.camera):
        assert {k: a[k] for k in ("frame", "M", "H", "OFX", "OFY", "cam")} == \
            {k: b[k] for k in ("frame", "M", "H", "OFX", "OFY", "cam")}
        assert (a["f13"] is None) == (b["f13"] is None)
        if a["f13"]:
            assert a["f13"] == pytest.approx(b["f13"])
    assert back.effect == 227 and back.manifest["tables"]["camera"]["rows"] == 41
    fields, fmt = back.manifest["tables"]["camera"]["fields"], back.manifest["tables"]["camera"]["format"]
    assert len(fields) == 8 and fmt == CAP.CAMERA_FMT                # one name per struct group


def test_two_writes_of_one_run_are_the_same_bytes_and_carry_no_clock(tmp_path):
    a = CAP.write(_cap(), tmp_path / "a.ff9cast")
    b = CAP.write(_cap(), tmp_path / "b.ff9cast")
    assert a.read_bytes() == b.read_bytes()
    with zipfile.ZipFile(a) as zf:
        assert {(i.date_time, i.compress_type) for i in zf.infolist()} == {((1980, 1, 1, 0, 0, 0),
                                                                            zipfile.ZIP_DEFLATED)}
    assert not list(tmp_path.glob("*.partial"))


def test_the_self_check_holds_one_frame_ahead_and_skips_the_repeated_last_frame():
    chk = _cap().manifest["self_checks"]["f13_next_row"]
    # 40 advancing frames: 39 pairs; the last real frame's floats describe a frame that never ran, and its
    # repeat does not advance -- neither pair is compared, so a camera still moving at the end is not refused
    assert chk["of"] == 39 and chk["agree"] == 39 and chk["control_same_row"] < 10


@pytest.mark.parametrize("term", ["H", "translation", "rotation"])
def test_the_self_check_sees_each_term(term):
    rows = SY.orbit_rows()
    idx = {"H": [12], "translation": [9, 10, 11], "rotation": [4]}[term]
    for r in rows:
        if r["f13"] is not None:
            for k in idx:
                r["f13"][k] += 1.0
    chk = _cap(rows).manifest["self_checks"]["f13_next_row"]
    assert chk["agree"] == 0


def test_a_mis_pinned_column_fails_the_self_check():
    rows = SY.orbit_rows()
    for r in rows:
        if r["f13"] is not None:
            r["f13"] = [float(v) for v in r["M"]] + [float(r["H"])]   # floats describing the SAME frame
    bad = _cap(rows).manifest["self_checks"]["f13_next_row"]
    assert bad["agree"] < bad["of"] / 2


def test_a_run_that_did_not_finish_or_has_no_camera_is_not_captured():
    with pytest.raises(CAP.CaptureError, match="did not finish"):
        CAP.build(SY.result(SY.orbit_rows(), outcome="timeout"), container_sha256="x", container_source="x",
                  kit_version="t")
    rows = SY.orbit_rows()
    rows[3]["M"] = None
    with pytest.raises(CAP.CaptureError, match="pinned camera"):
        _cap(rows)


def _rewrite(path, manifest=None, camera=None):
    with zipfile.ZipFile(path) as zf:
        man = json.loads(zf.read("manifest.json"))
        cam = zf.read("camera.bin")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("manifest.json", manifest if manifest is not None else json.dumps(man))
        zf.writestr("camera.bin", camera if camera is not None else cam)
    return man


@pytest.mark.parametrize("change, needle", [
    ({"major": 2}, "schema 2.x"), ({"schema": "something.else"}, "not an ff9mapkit capture"),
    ({"tables": {"camera": {"rows": 999}}}, "camera table"), ({"tables": {"camera": {"rows": "4"}}}, "not a count"),
])
def test_another_schema_or_a_broken_table_is_refused(tmp_path, change, needle):
    p = CAP.write(_cap(), tmp_path / "x.ff9cast")
    man = _rewrite(p)
    man.update(change)
    _rewrite(p, manifest=json.dumps(man))
    with pytest.raises(CAP.CaptureError, match=needle):
        CAP.read(p)


@pytest.mark.parametrize("damage", ["not a zip", "manifest not json", "manifest a list", "deflate corrupt"])
def test_a_damaged_capture_is_a_capture_error_never_a_crash(tmp_path, damage):
    p = CAP.write(_cap(), tmp_path / "x.ff9cast")
    if damage == "not a zip":
        p.write_bytes(b"not a zip")
    elif damage == "manifest not json":
        _rewrite(p, manifest="{not json")
    elif damage == "manifest a list":
        _rewrite(p, manifest="[1, 2]")
    else:
        data = bytearray(p.read_bytes())
        i = data.find(b"camera.bin") + len(b"camera.bin") + 8   # inside the first entry's deflate stream
        data[i:i + 16] = b"\xff" * 16
        p.write_bytes(bytes(data))
    with pytest.raises(CAP.CaptureError):
        CAP.read(p)


def test_matches_names_the_run():
    cap = _cap()
    kw = dict(container_sha256="ab" * 32, plugin_sha256=cap.manifest["plugin_sha256"], roll=0, caster="player")
    assert CAP.matches(cap, **kw)
    for k, v in (("container_sha256", "cd" * 32), ("roll", 1), ("caster", "enemy"), ("plugin_sha256", "x")):
        assert not CAP.matches(cap, **dict(kw, **{k: v}))
    # an older minor, or offsets that have since been corrected in the pin table, are not reused
    assert not CAP.matches(CAP.Capture(dict(cap.manifest, minor=CAP.MINOR - 1), cap.camera), **kw)
    assert not CAP.matches(CAP.Capture(dict(cap.manifest, pin={"view_matrix": 1}), cap.camera), **kw)
