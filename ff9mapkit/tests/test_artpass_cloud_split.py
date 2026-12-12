"""The Hollowmere art pass, split between a cloud lane with no game install and the local machine.

studies/village-cave-campaign/README.md, *Splitting an art pass*. Four seams make the split safe, and each is
held here, offline and without the install:

* `wire` TRIANGULATES UNDER ANY NUMPY. A cloud image's numpy can be newer than this PC's: 2.5 removed 2-D
  np.cross, which the walkmesh used;

* a REWIRE IN A FRESH CLONE keeps every committed layer row. finish.py's out/<key>/pieces.json and
  light_layers.json are gitignored, so a fresh clone has the art and the scene.toml but neither file; wire.py used
  to rewrite the scene.toml without its front pieces and lights. Every room's committed scene.toml must come back
  byte for byte (and, as the calibration, must NOT without the carry-over);
* the brief's EXPORTED TARGETS are numbers only: no palette, accent or picture of the game's;
* check.py GRADES AGAINST A TARGETS FILE in place of the brief, and writes beside the picture.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
BLOCKOUT = ROOT / "studies" / "village-cave-campaign" / "blockout"
PAINT = ROOT / "studies" / "field-painting"
# bare module names the two studies import each other by; kept out of the rest of the session
SHADOW = ("rooms", "planlib", "wire", "brief", "check", "paintlib", "censuslib")


@pytest.fixture
def study(monkeypatch):
    saved = {k: sys.modules.pop(k, None) for k in SHADOW}
    monkeypatch.syspath_prepend(str(PAINT))
    monkeypatch.syspath_prepend(str(BLOCKOUT))
    yield
    for k in SHADOW:
        sys.modules.pop(k, None)
        if saved[k] is not None:
            sys.modules[k] = saved[k]


def _fresh_clone_scene(RM, W, key, out, carry=True):
    room = RM.Room(key)
    room.out = out / key                       # a fresh clone: out/ is gitignored, so no pieces.json, no light_layers.json
    plan = room.plan().P
    pieces, lights, notes = W.layer_boxes(room) if carry else ({}, {}, [])
    return room, W.scene_toml(room, plan, pieces, room.kit_camera(), lights), notes


def test_fresh_clone_rewire_keeps_every_committed_scene(study, tmp_path):
    import rooms as RM
    import wire as W
    for key in RM.ORDER:
        room, got, _notes = _fresh_clone_scene(RM, W, key, tmp_path)
        want = room.scene_toml.read_text(encoding="utf-8").replace("\r\n", "\n")
        assert got == want, f"{key}: a rewire in a fresh clone would change {room.scene_toml.name}"


def test_without_the_carry_over_a_fresh_clone_drops_the_layers(study, tmp_path):
    """The calibration: the comparison above can fail, and fails exactly where the carry-over works."""
    import rooms as RM
    import wire as W
    room, bare, _ = _fresh_clone_scene(RM, W, "square", tmp_path, carry=False)
    want = room.scene_toml.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert "art/front_shrine__" in want and "art/front_shrine__" not in bare    # the shrine, depth-sliced
    _, kept, notes = _fresh_clone_scene(RM, W, "square", tmp_path)
    assert kept == want and any("4 front piece(s)" in n for n in notes)
    # a room with lamp-light layers (Cliff Hollow; the Lantern Inn too) keeps them, with their depth
    room, bare, _ = _fresh_clone_scene(RM, W, "mouth", tmp_path, carry=False)
    _, kept, notes = _fresh_clone_scene(RM, W, "mouth", tmp_path)
    assert "art/light_" in kept and "art/light_" not in bare
    assert any("light layer(s)" in n for n in notes)


def test_a_fresh_clone_triangulates_the_walkmesh_under_any_numpy(study, tmp_path):
    """numpy 2.5 removed np.cross on 2-D vectors (a ValueError; the first cloud run's image shipped 2.5.3), and
    `wire` broke inside plan.walkmesh(). The triangles' signed areas are written out by hand now, so the square's
    walkmesh comes out as committed, byte for byte, whichever numpy is installed; the plan's check runs too."""
    pytest.importorskip("scipy", reason="the art-pass study code needs scipy, which the kit does not install")
    import rooms as RM
    import wire as W
    room = RM.Room("square")
    plan = room.plan().P
    verts, tris, loops = plan.walkmesh()
    assert isinstance(plan.check(loops, verts, tris), list)
    obj = tmp_path / "walkmesh.obj"
    W.write_obj(obj, verts, tris, f"{room.name} ({room.title})")
    want = (room.dir / "walkmesh.obj").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert obj.read_text(encoding="utf-8") == want


def test_the_hand_written_cross_is_numpys_to_the_bit(study):
    """The calibration: planlib._orient equals the z of numpy's 3-D cross on the vectors padded with z = 0, which
    is what 2-D np.cross returned, bit for bit (the same products, subtracted in the same order)."""
    import planlib as PL
    A = np.random.default_rng(7).uniform(-4000.0, 4000.0, (5000, 3, 2))

    def pad(v):
        return np.concatenate([v, np.zeros(v.shape[:-1] + (1,))], -1)
    want = np.cross(pad(A[:, 1] - A[:, 0]), pad(A[:, 2] - A[:, 0]))[:, 2]
    assert np.array_equal(PL._orient(A[:, 0], A[:, 1], A[:, 2]), want)


def _brief():
    tg = {k: {"mood": [10.0, 20.0], "game": [5.0, 40.0]} for k in ("v02", "v10", "v25", "v50", "v75", "v90", "v98",
                                                                   "s50", "s90", "warm_share", "flat_share")}
    mood = [{"folder": f"fbg_n00_test_map{n}_0", "v25": 20.0 + n, "v75": 50.0 + n, "palette": [["#123456", 0.5]],
             "accents": [["#abcdef", 0.01]], "art": "installed", "s50": 30.0} for n in range(3)]
    return {"field": "x.field.toml", "canvas": [256, 192], "game_pixel": 4, "camera": {"pitch": 28.0},
            "depth_ruler": [], "camera_matches": [{"folder": "fbg_n01_other_0", "score": 1.0}], "mood": mood,
            "art": ["installed"], "palette": ["#112233"], "accents": ["#445566"], "targets": tg}


def test_exported_targets_are_numbers_only(study):
    import brief as B
    out = B.export_targets(_brief())
    assert set(out) == {"kind", "field", "canvas", "game_pixel", "mood", "targets"}
    assert out["kind"] == B.TARGETS_KIND
    assert all(set(m) == {"folder", "v25", "v75"} for m in out["mood"])
    assert set(out["targets"]) <= set(B.TARGET_KEYS)
    assert "#" not in json.dumps(out), "a colour of the game's leaked into the targets"
    no_targets = _brief()
    del no_targets["targets"]
    with pytest.raises(SystemExit):
        B.export_targets(no_targets)


def test_check_grades_against_a_targets_file(study, tmp_path, capsys):
    import brief as B
    import check as K
    t = B.export_targets(_brief())
    t["mood"] = []                                  # no mood room to draw the sheet from: the install is not here
    tfile = tmp_path / "targets.json"
    tfile.write_text(json.dumps(t), encoding="utf-8")
    rng = np.random.default_rng(1)
    pic = tmp_path / "pic" / "flat_art.png"
    pic.parent.mkdir()
    Image.fromarray(rng.integers(0, 255, (192, 256, 3), dtype=np.uint8), "RGB").save(pic)
    K.main([str(pic), "--targets", str(tfile)])
    printed = capsys.readouterr().out
    assert "middle value" in printed and "mood rooms" in printed
    assert json.loads((pic.parent / "check_last.json").read_text(encoding="utf-8"))["v50"] > 0
    brief_file = tmp_path / "brief.json"            # a brief is not a targets file
    brief_file.write_text(json.dumps(_brief()), encoding="utf-8")
    with pytest.raises(SystemExit):
        K.main([str(pic), "--targets", str(brief_file)])
