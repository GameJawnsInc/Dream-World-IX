"""``summon-view`` without the plugin: the cast camera, the cast ``.glb``, the ``.view.json`` sidecar, the
export from a capture and the CLI, on synthetic captures (``tests/_sfxcast_synth.py``). Runs on any OS.

The real-plugin proofs are ``studies/summon-viewing-export/view_gates.py g2`` (never pytest)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from ff9mapkit import cli
from ff9mapkit.models import _gltf_io
from ff9mapkit.models import gltf as G
from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.sfxhost import stage as ST
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import cast as CAST
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import gte
from ff9mapkit.summons.view import manifest as MAN
from tests import _sfxcast_synth as SY


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: a missing tmp game path raises, never auto-detects."""
    from ff9mapkit import config
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


# =========================================================== the camera: proper, exact, held
def _points(row):
    """Integer world points in front of a row's camera, with the exact float projection."""
    mr, mt = gte.matrix_from_words(row["M"])
    ri = CAM._inv([[v / gte.ONE for v in r] for r in mr])
    out = []
    for sx in (20, 160, 300):
        for sy in (20, 120, 210):
            for z in (300, 3000, 20000):
                c = [(sx - 160) * z / row["H"], (sy - 120) * z / row["H"], z]
                w = [round(sum(ri[i][k] * (c[k] - mt[k]) for k in range(3))) for i in range(3)]
                out.append((w, gte.pinhole(row["M"], row["H"], w)[:2]))
    return out


def _project(key, w, focal=None):
    p = F.view_point(w)
    rot = CAM.matrix_from_quat(key[1])
    d = [p[k] - key[0][k] for k in range(3)]
    g = [sum(rot[k][i] * d[k] for k in range(3)) for i in range(3)]
    f = focal if focal is not None else 120.0 / math.tan(key[2] / 2)
    return 160 + g[0] / -g[2] * f, 120 - g[1] / -g[2] * f


def _err(key, row, focal=None):
    return max(max(abs(a - b) for a, b in zip(_project(key, w, focal), e)) for w, e in _points(row))


def test_the_cast_camera_reproduces_the_plugins_projection():
    rows = SY.orbit_rows()
    for row in rows[:-1:7]:
        key = CAM.native_camera(row["M"], row["H"])
        assert _err(key, row) < 0.25
        # controls: one unit of focal distance, or the next frame's camera, is visibly wrong
        h = 120.0 / math.tan(key[2] / 2)
        assert _err(key, row, focal=h + 1) > 0.4
    nxt = CAM.native_camera(rows[8]["M"], rows[8]["H"])
    assert _err(nxt, rows[1]) > 5


def test_a_mirrored_view_matrix_is_held_not_written_as_a_camera():
    # det R = -1: no proper camera can image it, and a quaternion of an improper matrix is a wrong rotation
    mirrored = [4096, 0, 0, 0, 4096, 0, 0, 0, -4096, 0, 0, 3000]
    assert CAM.native_camera(mirrored, 300) is None
    rows = SY.orbit_rows(8)
    rows[3]["M"] = mirrored
    keys, notes = CAM.camera_track(rows)
    assert keys[3][1:4] == keys[2][1:4] and any("mirrored" in n and "[4]" in n for n in notes)


@pytest.mark.parametrize("axis, angle", [(a, t) for a in range(3) for t in (0.0, 0.7, 2.2, 3.0, math.pi)])
def test_quaternions_round_trip_through_every_branch(axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    m = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    back = CAM.matrix_from_quat(CAM.quat_from_matrix(m))
    assert all(back[r][k] == pytest.approx(m[r][k], abs=1e-9) for r in range(3) for k in range(3))


def test_the_synthetic_orbit_reaches_the_shapes_real_casts_have():
    """The fixture is only a fixture if it hits what real captures hit: quaternions from the trace<=0 branch
    and sign flips between consecutive keys (both measured on every G2 effect)."""
    keys = CAM.camera_track(SY.orbit_rows())[0]
    trace_neg = sum(1 for k in keys if sum(CAM.matrix_from_quat(k.rotation)[i][i] for i in range(3)) <= 0)
    flips = sum(1 for a, b in zip(keys, keys[1:]) if sum(x * y for x, y in zip(a.rotation, b.rotation)) < 0)
    assert trace_neg > 5 and flips >= 1


def test_a_degenerate_matrix_holds_the_previous_camera_and_says_so():
    rows = SY.orbit_rows(10)
    rows[4]["M"] = [0] * 12                                         # Ark ef381 f422's all-zero matrix
    keys, notes = CAM.camera_track(rows)
    assert [k.frame for k in keys] == list(range(1, 11))            # the repeated last frame is dropped
    assert keys[4][1:4] == keys[3][1:4] and keys[4].frame == 5      # frame 5 shows frame 4's camera
    assert keys[5][1:4] != keys[4][1:4]                              # and frame 6 its own again
    assert any("held the previous camera" in n and "[5]" in n for n in notes)
    assert CAM.native_camera([0] * 12, 300) is None


def test_off_centre_screen_offsets_are_reported():
    rows = SY.orbit_rows(6)
    rows[2]["OFX"] = 170
    assert any("not always (160, 120)" in n for n in CAM.camera_track(rows)[1])


def test_polar_returns_the_nearest_rotation():
    m = [[1.002, 0.001, 0.0], [-0.001, 0.998, 0.002], [0.0, -0.002, 1.001]]
    q = CAM.polar(m)
    qq = [[sum(q[i][k] * q[j][k] for k in range(3)) for j in range(3)] for i in range(3)]
    assert all(abs(qq[i][j] - (i == j)) < 1e-9 for i in range(3) for j in range(3))


# =========================================================== the cast .glb
def _keys(n=12):
    return CAM.camera_track(SY.orbit_rows(n))[0]


def test_the_cast_document_is_one_stepped_animation_with_an_animated_fov():
    gltf, blob = GLB.cast_document(_keys(), effect=227)
    assert [a["name"] for a in gltf["animations"]] == [GLB.ANIMATION]           # ONE animation: Blender plays #0
    an = gltf["animations"][0]
    assert {s["interpolation"] for s in an["samplers"]} == {"STEP"}
    # the CAMERA's channels, picked by their target -- its node, and the pointer at its fov -- never by
    # position: other parts of the cast (R5b's props) add channels, on time inputs of their own
    cam = next(i for i, n in enumerate(gltf["nodes"]) if n.get("name") == GLB.CAMERA_NODE)
    fov = "/cameras/%d/perspective/yfov" % gltf["nodes"][cam]["camera"]
    cam_ch = [c for c in an["channels"] if c["target"].get("node") == cam
              or ((c["target"].get("extensions") or {}).get("KHR_animation_pointer") or {}).get("pointer") == fov]
    assert len({an["samplers"][c["sampler"]]["input"] for c in cam_ch}) == 1   # one shared time base
    paths = [c["target"].get("path") for c in cam_ch]
    assert paths == ["translation", "rotation", "pointer"]
    # each channel drives the RIGHT track (a viewer reads channel -> sampler, never by position)
    kinds = {c["target"]["path"]: gltf["accessors"][an["samplers"][c["sampler"]]["output"]]["type"]
             for c in cam_ch}
    assert kinds == {"translation": "VEC3", "rotation": "VEC4", "pointer": "SCALAR"}
    ptr = cam_ch[2]["target"]["extensions"]["KHR_animation_pointer"]["pointer"]
    assert ptr == "/cameras/0/perspective/yfov" and "KHR_animation_pointer" in gltf["extensionsUsed"]
    gltf["buffers"] = [{"byteLength": len(blob)}]
    times = [v[0] for v in _gltf_io.decode_accessor(gltf, blob, an["samplers"][cam_ch[0]["sampler"]]["input"])]
    assert times == pytest.approx([f / 15.0 for f in range(1, 13)], abs=1e-6)  # frame f at f/15 s
    assert gltf["nodes"][0]["name"] == GLB.CAMERA_NODE and gltf["cameras"][0]["perspective"]["aspectRatio"] == 4 / 3


def test_the_cast_document_is_view_only_and_refused_on_import(tmp_path):
    gltf, blob = GLB.cast_document(_keys(), effect=227)
    assert F.is_view_only(gltf)
    p = GLB.write(gltf, blob, tmp_path / "c.glb")
    with pytest.raises(ValueError, match="VIEW-ONLY"):
        G.import_gltf(p)


def test_keys_that_do_not_increase_are_refused():
    k = _keys(4)
    with pytest.raises(ValueError, match="strictly increase"):
        GLB.cast_document([k[0], k[2], k[1]], effect=1)
    with pytest.raises(ValueError):
        GLB.cast_document([], effect=1)


# =========================================================== the .view.json sidecar
def test_the_sidecar_round_trips_and_refuses_what_it_does_not_know():
    doc = MAN.make(effect=227, glb="x_cast.glb", frame_start=1, frame_end=561, camera_node=GLB.CAMERA_NODE,
                   roll=0)
    assert MAN.loads(MAN.dumps(doc)) == doc and doc["fps"] == 15.0 and doc["resolution"] == [320, 240]
    for bad, needle in (({"schema": "other"}, "not an ff9mapkit"), ({"major": 2}, "schema 2.x"),
                        ({"frame_start": 9, "frame_end": 3}, "empty"), ({"fps": 0}, "frame rate"),
                        ({"fps": 14.985}, "whole frame rate"),
                        ({"resolution": [320]}, "resolution")):
        with pytest.raises(ValueError, match=needle):
            MAN.validate(dict(doc, **bad))
    d = dict(doc)
    del d["camera_node"]
    with pytest.raises(ValueError, match="missing"):
        MAN.validate(d)


# =========================================================== export from a capture, and the CLI
def _capture(tmp_path, n=20):
    cap = CAP.build(SY.result(SY.orbit_rows(n)), container_sha256="ab" * 32, container_source="synthetic",
                    kit_version="test")
    return CAP.write(cap, tmp_path / "ef227_r0_player.ff9cast")


def test_export_writes_the_glb_and_its_sidecar(tmp_path):
    res = CAST.export_cast(_capture(tmp_path))
    assert res["glb"].name == "ef227_r0_player_cast.glb" and res["view"].name == "ef227_r0_player_cast.view.json"
    doc = MAN.loads(res["view"].read_text(encoding="utf-8"))
    assert (doc["frame_start"], doc["frame_end"]) == res["frames"] == (1, 20) and doc["glb"] == res["glb"].name
    assert doc["camera_node"] == GLB.CAMERA_NODE and doc["capture"] == "ef227_r0_player.ff9cast"


def test_export_refuses_to_write_inside_the_repo(tmp_path):
    repo_out = Path(__file__).resolve().parents[1] / "summon-view-out"
    with pytest.raises(Exception, match="refusing"):
        CAST.export_cast(_capture(tmp_path), out=repo_out)
    assert not repo_out.exists()


def test_export_refuses_the_install_a_command_names_even_when_it_is_not_the_detected_one(tmp_path):
    game = tmp_path / "SomeOtherFF9"
    game.mkdir()
    with pytest.raises(Exception, match="inside the FF9 install") as e:
        CAST.export_cast(_capture(tmp_path), out=game / "FF9CustomMap", game=game)
    assert "summon-view" in str(e.value) and "SCRATCH" not in str(e.value)   # names summon-view's own default
    assert not (game / "FF9CustomMap").exists()


class _Staged:
    sha256 = "5e01f899e9090fc720f4fd563648f216f5f1f088c902d0f80aa04d34f31d43cd"   # the pinned x64 build
    dir = Path("bin")


def _fake_host(monkeypatch, rows, calls):
    from ff9mapkit.sfxhost import child
    monkeypatch.setattr(ST, "stage", lambda game, cache=None: _Staged())

    def run(blob, effnum, staged, **kw):
        calls.append(effnum)
        return dict(SY.result(rows, effect=effnum), plugin_sha256=staged.sha256)
    monkeypatch.setattr(child, "run", run)


def test_capture_reuses_a_matching_capture_and_recaptures_otherwise(tmp_path, monkeypatch):
    calls = []
    _fake_host(monkeypatch, SY.orbit_rows(10), calls)
    game = tmp_path / "game"
    game.mkdir()
    kw = dict(game=game, out=tmp_path / "o", container=b"stock bytes", container_source="test")
    p1, _c, reused1 = CAST.capture_effect(227, **kw)
    p2, _c, reused2 = CAST.capture_effect(227, **kw)
    assert (reused1, reused2, len(calls)) == (False, True, 1) and p1 == p2
    CAST.capture_effect(227, **dict(kw, container=b"edited bytes"))            # another container: new run
    CAST.capture_effect(227, **dict(kw, reuse=False))
    assert len(calls) == 3


def test_capture_with_props_records_them_and_reuses_only_a_props_capture(tmp_path, monkeypatch):
    from ff9mapkit.sfxhost import child
    monkeypatch.setattr(ST, "stage", lambda game, cache=None: _Staged())
    calls = []

    def run(blob, effnum, staged, **kw):
        calls.append((kw.get("props"), kw.get("keep_prims")))
        rows = SY.orbit_rows(6)
        SY.prims(rows, {i: [(1, b"\x00\x00\x00\x24" + bytes(24))] for i in range(len(rows))})
        res = dict(SY.result(rows, effect=effnum), plugin_sha256=staged.sha256)
        if kw.get("props"):
            res.update(SY.props(rows, container=blob))
        return res
    monkeypatch.setattr(child, "run", run)
    game = tmp_path / "game"
    game.mkdir()
    kw = dict(game=game, out=tmp_path / "o", container=b"stock bytes" * 4, container_source="test")
    _p, plain, _r = CAST.capture_effect(227, **kw)
    assert plain.arena is None and calls[-1] == (False, False)
    _p, cap, reused = CAST.capture_effect(227, props=True, **kw)
    assert not reused and calls[-1][0] is True, "a capture without props is not reused for props"
    assert all(getattr(cap, t) is not None for t in CAP.PROP_TABLES)
    _p, again, reused = CAST.capture_effect(227, props=True, **kw)
    assert reused and len(calls) == 2 and again.vram_sha == cap.vram_sha
    # a build without the prop pins captures without them, and says so
    said = []
    monkeypatch.setattr(CAST, "props_pinned", lambda sha: False)
    CAST.capture_effect(227, props=True, reuse=False, progress=said.append, **kw)
    assert calls[-1][0] is False and any("no measured prop offsets" in s for s in said)


def test_capture_refuses_a_run_whose_camera_fails_its_self_check(tmp_path, monkeypatch):
    rows = SY.orbit_rows(10)
    for r in rows:
        if r["f13"] is not None:
            r["f13"][12] += 5.0                                      # the zoom column disagrees
    _fake_host(monkeypatch, rows, [])
    game = tmp_path / "game"
    game.mkdir()
    with pytest.raises(CAST.CastError, match="self-check"):
        CAST.capture_effect(227, game=game, out=tmp_path / "o", container=b"x", container_source="t")
    assert not list((tmp_path / "o").glob("*.ff9cast"))


def test_the_default_folder_is_per_user_and_named_by_the_run():
    from ff9mapkit import provision
    assert CAST.default_out(227, 3, "enemy") == provision._user_dir("summon-view") / "ef227_r3_enemy"


def test_cli_export_from_a_capture(tmp_path, capsys):
    cap = _capture(tmp_path)
    assert cli.main(["summon-view", "export", "--capture", str(cap), "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "exported ef227's cast" in out and (tmp_path / "o" / "ef227_r0_player_cast.glb").is_file()


def test_cli_export_without_a_capture_says_how_to_make_one(tmp_path, capsys):
    assert cli.main(["summon-view", "export", "--capture", str(tmp_path / "none.ff9cast")]) == 2
    assert "summon-view capture" in capsys.readouterr().err


def test_cli_capture_needs_an_effect(capsys):
    assert cli.main(["summon-view", "capture"]) == 2
    assert "--ef" in capsys.readouterr().err


def test_cli_capture_off_windows_refuses_before_reading_anything(tmp_path, monkeypatch, capsys):
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr(ST, "sys", SimpleNamespace(platform="linux"))
    rc = cli.main(["summon-view", "capture", "--ef", "227", "--game", str(game), "--out", str(tmp_path / "o")])
    assert rc == 2 and "needs Windows" in capsys.readouterr().err
    assert not (tmp_path / "o").exists()


def test_the_cli_parses_every_action():
    p = cli.build_parser()
    a = p.parse_args(["summon-view", "make", "--ef", "186", "--roll", "2", "--caster", "enemy", "--recapture"])
    assert (a.action, a.ef, a.roll, a.caster, a.recapture) == ("make", 186, 2, "enemy", True)
    with pytest.raises(SystemExit):
        p.parse_args(["summon-view", "play"])
    json.dumps(vars(p.parse_args(["summon-view", "export", "--capture", "x"])), default=str)
