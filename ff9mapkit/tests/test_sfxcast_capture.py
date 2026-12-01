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
    kw = dict(container_sha256="ab" * 32, plugin_sha256=cap.manifest["plugin_sha256"], roll=0, caster="player",
              creature=False)
    assert CAP.matches(cap, **kw)
    for k, v in (("container_sha256", "cd" * 32), ("roll", 1), ("caster", "enemy"), ("plugin_sha256", "x")):
        assert not CAP.matches(cap, **dict(kw, **{k: v}))
    # an older minor, or offsets that have since been corrected in the pin table, are not reused
    assert not CAP.matches(CAP.Capture(dict(cap.manifest, minor=CAP.MINOR - 1), cap.camera), **kw)
    assert not CAP.matches(CAP.Capture(dict(cap.manifest, pin={"view_matrix": 1}), cap.camera), **kw)
    # a camera-only capture is not reused for a run that reads the creature, nor one without prims for gates
    assert not CAP.matches(cap, **dict(kw, creature=True))
    assert not CAP.matches(cap, **dict(kw, prims=True))


# =========================================================== the creature tables (minor 1)
_EYE = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
_CONTAINER = b"a container's bytes"
_CSHA = __import__("hashlib").sha256(_CONTAINER).hexdigest()


def _blocks(i):
    return [SY.words([[0.5, 0, 0], [0, 0.5, 0], [0, 0, 0.5]], (10 * i, -k, 300 * k)) for k in range(3)]


def _creature_cap(prims=True, **kw):
    rows = SY.orbit_rows(12)
    SY.creature(rows, {i: {"anchor": SY.words(_EYE, (i, 0, 0)), "bones": _blocks(i), "hide": 2 if i == 5 else 0}
                       for i in (3, 4, 5, 8)})
    if prims:
        SY.prims(rows, {3: [(7, b"\x00\x00\x00\x20" + b"\x01" * 12)], 5: [(9, b"ab"), (-4, b"")]})
    return CAP.build(SY.result(rows), container_sha256=_CSHA, container_source="synthetic", kit_version="test",
                     container=_CONTAINER, bone_count=3, **kw)


def test_the_creature_tables_round_trip_byte_for_byte(tmp_path):
    cap = _creature_cap()
    p = CAP.write(cap, tmp_path / "x.ff9cast")
    back = CAP.read(p)
    assert back.summon == cap.summon and back.bones == cap.bones and back.prims == cap.prims
    assert back.container == _CONTAINER and back.bone_count == 3
    assert CAP.write(back, tmp_path / "y.ff9cast").read_bytes() == p.read_bytes()
    t = back.manifest["tables"]
    # rows 3-12 read a block (drawn on 3, 4, 5, 8; the stale pointer re-read in between and after)
    assert t["summon"]["rows"] == len(back.camera) and t["bones"]["rows"] == 10 and t["prims"]["rows"] == 3
    # every row that read a block names it; the block is the one that row read
    assert back.bones_of(4) == [(list(r9), list(t3)) for r9, t3 in _blocks(4)]
    assert back.bones_of(0) is None and back.summon[0]["active"] == 0
    s5 = back.summon[5]
    assert (s5["hide"], s5["in_arena"], s5["moved"], s5["anchor_read"]) == (2, True, True, True)
    assert back.summon[6]["moved"] is False and back.summon[6]["bones_row"] >= 0   # stale: read, not drawn
    assert back.prims[0] == (3, 7, b"\x00\x00\x00\x20" + b"\x01" * 12) and back.prims[2] == (5, -4, b"")


def test_a_capture_without_prims_has_no_prims_table(tmp_path):
    back = CAP.read(CAP.write(_creature_cap(prims=False), tmp_path / "x.ff9cast"))
    assert back.prims is None and "prims" not in back.manifest["tables"] and back.summon is not None


def test_the_container_must_be_the_one_the_run_played():
    rows = SY.creature(SY.orbit_rows(4), {})
    with pytest.raises(CAP.CaptureError, match="not the one the run played"):
        CAP.build(SY.result(rows), container_sha256="ab" * 32, container_source="x", kit_version="t",
                  container=b"other", bone_count=3)


def test_a_run_whose_creature_columns_are_partial_is_not_captured():
    rows = SY.creature(SY.orbit_rows(4), {})
    del rows[2]["summon"]
    with pytest.raises(CAP.CaptureError, match="missing on some frames"):
        CAP.build(SY.result(rows), container_sha256="x", container_source="x", kit_version="t", bone_count=3)
    rows = SY.creature(SY.orbit_rows(4), {1: {"anchor": SY.words(_EYE, (0, 0, 0)), "bones": _blocks(1)[:2]}})
    with pytest.raises(CAP.CaptureError, match="not the creature's 3"):
        CAP.build(SY.result(rows), container_sha256="x", container_source="x", kit_version="t", bone_count=3)


def _rewrite_entry(path, name, data):
    with zipfile.ZipFile(path) as zf:
        entries = {n: zf.read(n) for n in zf.namelist()}
    entries[name] = data
    with zipfile.ZipFile(path, "w") as zf:
        for n, d in entries.items():
            zf.writestr(n, d)


@pytest.mark.parametrize("damage, needle", [
    ("container", "embedded container"), ("bones short", "bones table"), ("prims tail", "past its last record"),
    ("prims torn", "ends inside a record"), ("block index", "names bone block"),
])
def test_a_damaged_creature_table_is_refused(tmp_path, damage, needle):
    import struct
    p = CAP.write(_creature_cap(), tmp_path / "x.ff9cast")
    with zipfile.ZipFile(p) as zf:
        bones, prims, summon = zf.read("bones.bin"), zf.read("prims.bin"), bytearray(zf.read("summon.bin"))
    if damage == "container":
        _rewrite_entry(p, "container.bin", b"swapped")
    elif damage == "bones short":
        _rewrite_entry(p, "bones.bin", bones[:-2])
    elif damage == "prims tail":
        _rewrite_entry(p, "prims.bin", prims + b"\x00")
    elif damage == "prims torn":
        _rewrite_entry(p, "prims.bin", prims[:8])
    else:
        size = struct.calcsize(CAP.SUMMON_FMT)
        struct.pack_into("<i", summon, 4 * size + size - 4, 999)          # row 4's bones_row
        _rewrite_entry(p, "summon.bin", bytes(summon))
    with pytest.raises(CAP.CaptureError, match=needle):
        CAP.read(p)


@pytest.mark.parametrize("rows, bone_count", [(10 ** 6, 3), (5, 0)])
def test_a_bones_table_that_cannot_fit_its_summon_rows_is_refused_before_it_is_read(tmp_path, rows, bone_count):
    p = CAP.write(_creature_cap(), tmp_path / "x.ff9cast")
    with zipfile.ZipFile(p) as zf:
        man = json.loads(zf.read("manifest.json"))
    man["tables"]["bones"].update(rows=rows, bone_count=bone_count)
    _rewrite_entry(p, "manifest.json", json.dumps(man))
    with pytest.raises(CAP.CaptureError, match="does not fit"):
        CAP.read(p)


def test_a_capture_is_reused_only_for_the_bone_count_the_kit_reads_now():
    cap = _creature_cap(prims=False)
    kw = dict(container_sha256=_CSHA, plugin_sha256=cap.manifest["plugin_sha256"], roll=0, caster="player")
    assert CAP.matches(cap, creature=3, **kw) and not CAP.matches(cap, creature=1, **kw)


def test_an_empty_bone_block_is_no_block_so_what_build_writes_read_reads(tmp_path):
    rows = SY.creature(SY.orbit_rows(6), {2: {"anchor": SY.words(_EYE, (0, 0, 0)), "bones": []}})
    cap = CAP.build(SY.result(rows), container_sha256="ab" * 32, container_source="s", kit_version="t", bone_count=0)
    back = CAP.read(CAP.write(cap, tmp_path / "x.ff9cast"))
    assert back.bones == [] and all(s["bones_row"] == -1 for s in back.summon)


def test_the_seed_word_a_roll_writes_is_part_of_the_capture_identity(monkeypatch):
    from ff9mapkit import sfxplugin
    cap = _creature_cap(prims=False)
    kw = dict(container_sha256=_CSHA, plugin_sha256=cap.manifest["plugin_sha256"], roll=0, caster="player")
    assert CAP.matches(cap, **kw) and "seed" in cap.manifest["pin"]["host"]
    pin = sfxplugin.PINNED_BUILDS[cap.manifest["plugin_sha256"]]
    monkeypatch.setitem(pin, "host", dict(pin["host"], seed=pin["host"]["seed"] + 4))
    assert not CAP.matches(cap, **kw)                                      # a corrected seed RVA re-captures


def test_a_creature_capture_is_reused_only_for_what_it_holds():
    cap = _creature_cap(prims=False)
    kw = dict(container_sha256=_CSHA, plugin_sha256=cap.manifest["plugin_sha256"], roll=0, caster="player")
    assert CAP.matches(cap, **kw) and not CAP.matches(cap, **dict(kw, prims=True))
    assert CAP.matches(_creature_cap(), **dict(kw, prims=True))
    # the creature pins are part of the identity: a corrected host offset re-captures
    assert "host" in cap.manifest["pin"] and "data_anchor" in cap.manifest["pin"]["host"]
    assert not CAP.matches(CAP.Capture(dict(cap.manifest, pin=dict(cap.manifest["pin"], host={})), cap.camera,
                                       cap.summon, cap.bones, None, _CONTAINER), **kw)
