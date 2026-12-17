"""A Blender round trip drops one face of each two-sided pair (it cannot hold two faces on the same three vertices),
and the engine culls back faces: a thin part then shows from one side only (the Narciss lost a fin in game, rung C45).
``model-import``'s re-rig puts the dropped faces back (``gltf._restore_two_sided``)."""
from __future__ import annotations

from ff9mapkit.models import gltf as G

QUAD = [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 100.0, 0.0), (0.0, 100.0, 0.0), (50.0, 50.0, 80.0)]


def _orig():
    """A quad drawn on both sides (two pairs) and a one-sided spike."""
    return [{"name": "mesh0", "verts": list(QUAD),
             "submeshes": [{"material_idx": 0, "tris": [[0, 1, 2], [0, 2, 3], [2, 1, 0], [3, 2, 0], [0, 1, 4]]}]}]


def _blender(*, move=None):
    """The same part after Blender: renumbered, a seam-split copy of corner 2, float noise, ONE side of the quad,
    and a triangle the author added."""
    order = [3, 0, 4, 2, 1]                              # edited index k holds original corner order[k]
    verts = [tuple(c + 3e-5 for c in QUAD[i]) for i in order] + [QUAD[2]]   # 5: a seam-split copy of corner 2
    if move is not None:
        verts[order.index(move)] = tuple(c + 1.0 for c in verts[order.index(move)])
    e = {i: order.index(i) for i in range(5)}
    tris = [[e[0], e[1], 5], [e[0], 5, e[3]], [e[0], e[1], e[4]], [e[4], e[1], e[3]]]
    return [{"name": "mesh0", "verts": verts, "submeshes": [{"material_idx": 0, "tris": tris}]}], e


def test_two_sided_pairs_are_opposite_windings_on_the_same_corners():
    pairs = G._two_sided_pairs(_orig()[0])
    assert sorted(tuple(sorted(G._cyclic(t) for (t, _s) in p)) for p in pairs) == [
        ((0, 1, 2), (0, 2, 1)), ((0, 2, 3), (0, 3, 2))]
    same = {"submeshes": [{"tris": [[0, 1, 2], [1, 2, 0]]}]}   # the same face listed twice is not two-sided
    assert G._two_sided_pairs(same) == []


def test_the_faces_blender_dropped_come_back_on_the_edited_vertices():
    edited, e = _blender()
    assert G._restore_two_sided(edited, _orig()) == {"mesh0": (2, 0)}
    tris = edited[0]["submeshes"][0]["tris"]
    assert len(tris) == 6 and tris[:4] == _blender()[0][0]["submeshes"][0]["tris"]   # the edit's own, untouched
    back = {G._cyclic(tuple(t)) for t in tris[4:]}
    assert back == {G._cyclic((5, e[1], e[0])), G._cyclic((e[3], 5, e[0]))}   # reversed, on the edit's vertices
    assert G._restore_two_sided(edited, _orig()) == {"mesh0": (0, 0)}           # once


def test_a_pair_the_edit_moved_is_left_as_the_edit_has_it():
    edited, _e = _blender(move=3)                        # corner 3 dragged: the second pair is the author's now
    assert G._restore_two_sided(edited, _orig()) == {"mesh0": (1, 1)}
    assert len(edited[0]["submeshes"][0]["tris"]) == 5
    other = [{"name": "mesh9", "verts": [], "submeshes": []}]
    assert G._restore_two_sided(other, _orig()) == {}   # a part the source does not have: nothing to restore
