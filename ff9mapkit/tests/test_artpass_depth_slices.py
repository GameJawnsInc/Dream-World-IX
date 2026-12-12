"""The Hollowmere art pass's depth slices: a front piece cut into layers by its own depth.

studies/village-cave-campaign/README.md, *Depth-sliced front pieces*. A front piece was one layer at its foot's depth;
the engine depth-tests a walker per vertex, so his head was drawn through a tall piece he stood close behind. The cut
(artpass/slices.py, pure numpy/scipy) groups the piece's pixels by the render's depth and gives each group its own
layer. Held here, offline:

* the slices COVER the piece, each pixel's slice depth within half a step of the pixel's own (the point of the cut);
* neighbours OVERLAP, so no bilinear hairline opens between two layers, and never grow outside the piece;
* a FLAT piece stays ONE layer, and a few stray pixels never make a layer;
* a silhouette pixel carrying the BACKGROUND's depth is cleaned away before the cut;
* wire.py writes one ``[[layers]]`` row a slice at the slice's own depth, and a rewire in a fresh clone (no
  pieces.json) brings those rows back byte for byte.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy", reason="the art-pass slicer needs scipy, which the kit does not install")

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "studies" / "village-cave-campaign"
SHADOW = ("rooms", "planlib", "wire", "slices")


@pytest.fixture
def study(monkeypatch):
    saved = {k: sys.modules.pop(k, None) for k in SHADOW}
    monkeypatch.syspath_prepend(str(STUDY / "artpass"))
    monkeypatch.syspath_prepend(str(STUDY / "blockout"))
    yield
    for k in SHADOW:
        sys.modules.pop(k, None)
        if saved[k] is not None:
            sys.modules[k] = saved[k]


def _spire(h=240, w=80):
    """An upright spike: a triangle mask whose depth falls steadily from its foot (1700) to its tip (1580)."""
    yy, xx = np.mgrid[0:h, 0:w]
    mask = np.abs(xx - w / 2) < 5 + yy * (w / 2 - 5) / h           # ten wide at the tip
    z = 1580.0 + 120.0 * yy / (h - 1) + 0.0 * xx
    return mask, z


def test_slices_cover_the_piece_within_half_a_step(study):
    import slices as SL
    mask, z = _spire()
    step = 8.8
    parts = SL.depth_slices(mask, z, step, overlap=0)
    assert len(parts) >= 12                                       # 120 of depth in 8.8 steps
    zs = [zi for _m, zi in parts]
    assert zs == sorted(zs) and len(set(zs)) == len(zs)           # nearest first, no two at one depth
    seen = np.zeros(mask.shape, int)
    for m, zi in parts:
        seen += m
        assert np.abs(z[m] - zi).max() <= step / 2 + 0.5 + 1e-6    # half a step, and the rounding to an integer
    assert np.array_equal(seen == 1, mask) and seen.max() == 1    # every pixel in exactly one slice, none outside


def test_neighbouring_slices_overlap_and_stay_inside_the_piece(study):
    import slices as SL
    mask, z = _spire()
    bare = SL.depth_slices(mask, z, 8.8, overlap=0)
    parts = SL.depth_slices(mask, z, 8.8, overlap=2)
    assert [zi for _m, zi in parts] == [zi for _m, zi in bare]
    for (m, _z), (m0, _z0) in zip(parts, bare):
        assert not (m & ~mask).any() and (m0 & ~m).sum() == 0     # grown, never outside the piece
    for (a, _za), (b, _zb) in zip(parts, parts[1:]):
        assert (a & b).sum() > 0, "two neighbouring slices leave a bilinear hairline between them"
    for (a, _za), (b, _zb) in zip(bare, bare[1:]):                # the calibration: without the overlap they only touch
        assert (a & b).sum() == 0


def test_a_flat_piece_stays_one_layer_and_strays_make_none(study):
    import slices as SL
    mask = np.ones((60, 90), bool)
    z = np.full(mask.shape, 1500.0)
    z[:, 45:] += 3.0                                               # well inside one step
    assert len(SL.depth_slices(mask, z, 8.8)) == 1
    z[10, 10:20] = 1700.0                                          # ten stray pixels far behind: not a layer
    parts = SL.depth_slices(mask, z, 8.8)
    assert len(parts) == 1 and parts[0][0].all()
    assert len(SL.depth_slices(mask, z, 8.8, min_px=5)) == 2       # ...unless ten pixels are allowed to be one
    assert SL.depth_slices(np.zeros((4, 4), bool), z[:4, :4], 8.8) == []
    whole = SL.depth_slices(mask, z, 0)
    assert len(whole) == 1 and whole[0][1] in (1500, 1502, 1503)


def test_clean_depth_takes_out_a_silhouette_pixel_of_the_background(study):
    import slices as SL
    mask, z = _spire()
    bad = z.copy()
    edge = mask & ~np.roll(mask, 1, axis=1)                        # the west silhouette
    bad[edge | ~mask] = 4000.0                                     # each carries the far wall's depth, as all outside does
    assert np.abs(bad - z)[mask].max() > 2000
    got = SL.clean_depth(mask, bad)
    assert np.abs(got - z)[mask].max() < 3.0                       # the piece's own depth again, to a few rows' worth
    assert (got[~mask] == 4000.0).all()                            # outside the piece nothing is touched


def test_a_sparse_slice_is_cut_into_tighter_parts_that_cover_it(study):
    import slices as SL
    yy, xx = np.mgrid[0:400, 0:600]
    r = np.hypot((xx - 300) / 290.0, (yy - 200) / 190.0)
    ring = (r > 0.93) & (r < 1.0)                                  # a mound's contour: a closed ring
    arc = ring & (yy < 200) & (xx < 300)                           # a round wall's: a quarter of it, most of its box empty

    def box(m):
        ys, xs = np.nonzero(m)
        return (ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)
    parts = SL.split_sparse(arc, min_side=100)
    assert 2 <= len(parts) <= 4
    assert np.array_equal(np.any(parts, 0), arc)                   # together they are the arc, nothing more
    assert sum(box(p) for p in parts) < 0.75 * box(arc)            # ...in less texture
    whole = np.sum(parts, 0)
    assert whole.max() == 2 and (whole == 2).sum() > 0             # the parts overlap over each cut
    assert len(SL.split_sparse(ring, min_side=100)) == 1           # a closed ring gains nothing by it: left whole
    assert len(SL.split_sparse(r < 1.0, min_side=100)) == 1        # dense: left whole
    assert len(SL.split_sparse(arc)) == 1                          # under the default 320 a side: left whole
    assert SL.split_sparse(np.zeros((8, 8), bool)) == []


def test_step_for_is_the_depth_a_height_makes(study):
    import slices as SL
    assert SL.step_for(36.0, 440.0) == pytest.approx(64.66, abs=0.01)   # a walker's head at the cave camera: 65 nearer
    assert SL.step_for(27.0, 440.0) == pytest.approx(49.94, abs=0.01)   # ...and 50 at the interiors' (the README's)


def test_wire_writes_one_layer_a_slice_and_a_fresh_clone_keeps_them(study, tmp_path):
    import rooms as RM
    import wire as W
    from PIL import Image
    room = RM.Room("hall")
    plan, cam0 = room.plan().P, room.kit_camera()
    room.art = tmp_path / "art"
    room.art.mkdir()
    Image.new("RGB", (8, 8)).save(room.art / "plate.png")
    name = sorted(plan.pieces.items())[0][1][0]
    slices = [{"image": f"front_{name}__{n:02d}.png", "position": [10 + n, 20 + 5 * n], "size": [30, 8], "z": 1400 + 9 * n}
              for n in range(3)]
    for sl in slices:
        Image.new("RGBA", (120, 32)).save(room.art / sl["image"])
    pieces = {name: {"index": 10, "position": [10, 20], "size": [32, 18], "slices": slices}}
    text = W.scene_toml(room, plan, pieces, cam0, {})
    rows = [b for b in text.split("\n\n") if f"front_{name}__" in b]
    assert len(rows) == 3 and f'front_{name}.png' not in text
    for sl, row in zip(slices, rows):
        assert f'image = "art/{sl["image"]}"' in row and f"z = {sl['z']}" in row     # the slice's depth, not the foot's
    # a fresh clone: the scene.toml and the PNGs are there, pieces.json is not
    scene = tmp_path / "x.scene.toml"
    scene.write_text(text, encoding="utf-8")
    kept = W.committed_layers(scene)["front"]
    assert [s["z"] for s in kept[name]["slices"]] == [s["z"] for s in slices]
    assert kept[name]["position"] == [10, 20] and kept[name]["size"] == [32, 18]     # the slices' union
    assert W.scene_toml(room, plan, kept, cam0, {}) == text
