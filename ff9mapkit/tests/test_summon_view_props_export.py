"""THE EXPORT of the props (``ff9mapkit.summons.view.props`` ``tracks`` / ``attach`` / ``manifest_block``, through
``glb.cast_document`` and ``cast.export_cast``), on synthetic casts (``tests/_props_synth``) read back the way a
viewer reads them: THE CONTINUITY LAW (a linked draw keeps its slot's node, the rest the NEAREST previous node,
never arena order; stacked draws a node each; the repeated last row dropped), the prop nodes (TRS rebuilding
the draw's matrix -- mirror and flattened axis included -- hidden = scale 0, each track on its own strictly
increasing change-only input from the first key frame to the last, still ONE animation; doubleSided by cull
class; THE WINDING RULE; the view-only stamp; morph targets and one-hot STEP weights for an exploded family; a
multi-bone family as a skin of flat joints), the creature's indices held, and the sidecar's validated
``props`` block -- R5b's CI 8, 9 and 10. No game byte, no DLL."""
from __future__ import annotations

import bisect
import functools
import json
import math
from collections import Counter

import pytest

from ff9mapkit.models import _gltf_io
from ff9mapkit.models import gltf as G
from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import cast as CAST
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import manifest as MAN
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS
from tests import test_summon_view_props_identify as TI

ONE = 4096
IDENT = PS.IDENT
S = F.SCALE


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: ``export_cast`` guards its output through ``summons.export.assert_local_only``,
    which resolves the game folder -- with this, from nothing (no user config, no registry, no Steam library)."""
    from ff9mapkit import config
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


def M(t=(0, 0, 0), r9=IDENT):
    return (tuple(r9), tuple(t))


# ------------------------------------------------------------------ evaluating a WRITTEN document
class Doc:
    """A cast document read the way a viewer reads it: each channel through its OWN sampler input, held STEP (the
    last key at or before a time, the first before it), each node's world composed down its parents."""

    def __init__(self, gltf, blob):
        self.g, self.b = gltf, blob
        an = gltf["animations"]
        assert len(an) == 1 and an[0]["name"] == GLB.ANIMATION            # still ONE animation
        self.an = an[0]
        self.tracks = {}
        for c in self.an["channels"]:
            s = self.an["samplers"][c["sampler"]]
            times = [v[0] for v in self.dec(s["input"])]
            vals = self.dec(s["output"])
            if c["target"].get("path") == "weights":
                n = len(vals) // len(times)
                vals = [tuple(v[0] for v in vals[k * n:(k + 1) * n]) for k in range(len(times))]
            self.tracks[(c["target"].get("node"), c["target"]["path"])] = (times, vals)
        self.parent = {ch: i for i, n in enumerate(gltf["nodes"]) for ch in n.get("children", [])}

    def dec(self, acc):
        return _gltf_io.decode_accessor(self.g, self.b, acc)

    def node(self, name):
        return next(i for i, n in enumerate(self.g["nodes"]) if n.get("name", "").replace(G.VIEW_NAME_MARK, "") == name)

    def value(self, node, path, frame):
        n = self.g["nodes"][node]
        if (node, path) not in self.tracks:
            return n.get(path, {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}.get(path))
        times, vals = self.tracks[(node, path)]
        i = bisect.bisect_right(times, F.frame_time(frame) + 1e-4) - 1     # float32 times: 1/15 s apart

        return list(vals[max(i, 0)])

    def local(self, node, frame):
        t, r, s = (self.value(node, p, frame) for p in ("translation", "rotation", "scale"))
        m = CAM.matrix_from_quat(r)
        return [[m[i][0] * s[0], m[i][1] * s[1], m[i][2] * s[2], t[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]

    def world(self, node, frame):
        m = self.local(node, frame)
        return _mul(self.world(self.parent[node], frame), m) if node in self.parent else m

    def prims(self, node):
        return self.g["meshes"][self.g["nodes"][node]["mesh"]]["primitives"]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _flat(rows):
    return [c for r in rows for c in r]


def _close(got, want, tol):
    """Two lists of points equal within ``tol`` on every component (float32 read back)."""
    got, want = _flat(got), _flat(want)
    return len(got) == len(want) and max((abs(a - b) for a, b in zip(got, want)), default=0.0) <= tol


def _apply(m, p):
    return [m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3)]


def _document(cap, *, creature=None, look=None):
    """``cap`` placed and written: ``(placement, tracks, keys, gltf, blob)``."""
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    gltf, blob = GLB.cast_document(keys, effect=999, creature=creature, props=functools.partial(
        P.attach, pl=pl, trs=trs, key_frames=frames, **({"look": look} if look else {})))
    return pl, trs, keys, gltf, blob


def _draw(row, t, *, slot=None, family=0, record=0, off=0, r9=IDENT):
    return P.Draw(row, row + 1, off, family, record, slot, "T1" if slot is not None else "T2", 0,
                  ((*r9, *t),), {}, 3, 1.0)


def _placement(rows, draws, families=1):
    """A bare placement over ``rows`` camera rows (frames ``row + 1``) holding ``draws``, for the track rules."""
    fam = P.Family(0x1000, False, 1, (), (), ())
    return P.Placement([dataclass_replace(fam, geom=0x1000 + 0x100 * i) for i in range(families)], [],
                       draws=list(draws), frames=list(range(1, rows + 1)))


def dataclass_replace(obj, **kw):
    import dataclasses
    return dataclasses.replace(obj, **kw)


def _xs(t):
    return [None if d is None else d.block[0][9] for d in t.draws]


def _ts(t):
    return [None if d is None else tuple(d.block[0][9:12]) for d in t.draws]


# ================================================================ CI 8: THE CONTINUITY LAW
def test_copies_that_swap_places_in_the_arena_keep_their_nodes_by_nearest_translation():
    """Two unlinked copies of a GEOM (found through T2, by the linked copy after them) swap places in the arena
    on row 2 and back on row 3: each node follows its copy by NEAREST translation -- read in arena order, both
    nodes would jump across the screen and back."""
    w = TI.World([TI.ring()])
    lay = {}
    for row, (a, b) in {1: ((-1500, 0, 0), (1500, 0, 0)), 2: ((1530, 0, 0), (-1530, 0, 0)),
                        3: ((-1560, 0, 0), (1560, 0, 0))}.items():
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": M(a)}, {"packets": w.packets(0, a, row=row)},
                    {"gap": PS.SEPARATOR}, {"matrix": M(b)}, {"packets": w.packets(0, b, row=row)},
                    {"gap": PS.SEPARATOR}, {"matrix": M((0, 1500, 0)), "slots": [(4, 0)]},
                    {"packets": w.packets(0, (0, 1500, 0), row=row)}]
    pl = P.place(w.cast(lay))
    assert [(d.row, d.tier) for d in pl.draws if d.row == 2] == [(2, "T2"), (2, "T2"), (2, "T1")]
    trs = P.tracks(pl, [1, 2, 3, 4])
    assert [_xs(t) for t in trs] == [[None, -1500, -1530, -1560], [None, 1500, 1530, 1560], [None, 0, 0, 0]]
    assert [t.name for t in trs] == ["ff9_prop_%05x_%02d" % (w.bases[0], k) for k in range(3)]
    assert [t.slots for t in trs] == [(), (), (4,)]


def test_three_unlinked_copies_apart_in_y_and_z_keep_their_nodes_by_nearest_translation_in_3d():
    """THE CONTINUITY LAW's greedy pairing past two copies, in three dimensions: three unlinked copies at one x,
    apart only in y and z, listed in a new arena order on each key. Every copy is paired by distance (none left
    to the lowest free node by elimination) and the distance is over x, y AND z -- on x alone every pair ties
    and arena order would decide; on x and y the copies at y 10 would tie."""
    a, b, c = (0, 0, 0), (0, 1000, 0), (0, 0, 1000)
    step = {1: ((0, 1010, 10), (0, 10, 1010), (0, 10, 10)),        # arena order: b's copy, c's, a's
            2: ((0, 20, 1020), (0, 20, 20), (0, 1020, 20))}        # arena order: c's, a's, b's
    draws = [_draw(0, t) for t in (a, b, c)] + [_draw(r, t) for r, ts in step.items() for t in ts]
    trs = P.tracks(_placement(3, draws), [1, 2, 3])
    assert [_ts(t) for t in trs] == [[a, (0, 10, 10), (0, 20, 20)], [b, (0, 1010, 10), (0, 1020, 20)],
                                     [c, (0, 10, 1010), (0, 20, 1020)]]


def test_rule_two_ties_go_by_arena_order_then_the_lower_node():
    """THE CONTINUITY LAW rule 2's ties, as the docstring states them: two draws EQUALLY near the one previous node
    -- the one first in the arena continues it, the other opens a node; one draw equally near two previous nodes
    continues the LOWER one."""
    pl = _placement(2, [_draw(0, (0, 0, 0)), _draw(1, (100, 0, 0)), _draw(1, (-100, 0, 0))])
    assert [_xs(t) for t in P.tracks(pl, [1, 2])] == [[0, 100], [None, -100]]
    pl = _placement(2, [_draw(0, (0, 0, 0)), _draw(1, (-100, 0, 0)), _draw(1, (100, 0, 0))])
    assert [_xs(t) for t in P.tracks(pl, [1, 2])] == [[0, -100], [None, 100]]       # the arena decides, not x
    pl = _placement(2, [_draw(0, (-100, 0, 0)), _draw(0, (100, 0, 0)), _draw(1, (0, 0, 0))])
    assert [_xs(t) for t in P.tracks(pl, [1, 2])] == [[-100, 0], [100, None]]


def test_a_linked_draw_keeps_its_slots_node_even_where_another_is_nearer():
    """The slot linked at a draw names it across ticks: its draw continues the node its slot's draw held on the
    previous key, however far it moved; the unlinked draw takes the node left."""
    pl = _placement(3, [_draw(0, (0, 0, 0), slot=4), _draw(0, (1000, 0, 0)),
                        _draw(1, (1000, 0, 0), slot=4), _draw(1, (0, 0, 0))])
    a, b = P.tracks(pl, [1, 2, 3])
    assert (_xs(a), _xs(b)) == ([0, 1000, None], [1000, 0, None])


def test_no_draw_on_a_key_is_dropped_even_two_naming_one_slot():
    """Every draw on a key is in exactly one node: two draws of one key linked at ONE slot (which ``place`` never
    gives -- a slot links one matrix a tick) are two nodes, the first continuing the slot's node, never one
    overwriting the other."""
    pl = _placement(2, [_draw(0, (0, 0, 0), slot=4), _draw(1, (10, 0, 0), slot=4), _draw(1, (900, 0, 0), slot=4)])
    trs = P.tracks(pl, [1, 2])
    assert [_xs(t) for t in trs] == [[0, 10], [None, 900]]


def test_leftovers_take_the_lowest_free_node_then_a_new_one_and_stacked_draws_a_node_each():
    """No previous node to follow (the family was hidden on the key before): the lowest free node, then new ones
    -- three draws stacked at ONE matrix (the game draws all three) are three nodes."""
    pl = _placement(5, [_draw(0, (0, 0, 0)), _draw(0, (500, 0, 0)), _draw(2, (900, 0, 0)),
                        _draw(3, (5, 5, 5)), _draw(3, (5, 5, 5)), _draw(3, (5, 5, 5))])
    trs = P.tracks(pl, [1, 2, 3, 4, 5])
    assert [_xs(t) for t in trs] == [[0, None, 900, 5, None], [500, None, None, 5, None],
                                     [None, None, None, 5, None]]


def test_stacked_copies_through_place_are_a_node_each():
    """Three copies at one matrix in a tick (CI 3's stacked case), placed: three draws, three nodes."""
    _w, cap = TI._three_copies(stacked=True)
    pl = P.place(cap)
    trs = P.tracks(pl, [1, 2, 3, 4])
    assert len(trs) == 3 and [t.shown for t in trs] == [1, 1, 1]
    assert len({id(t.draws[1]) for t in trs}) == 3


def test_a_flipbook_of_families_shows_each_node_only_on_its_ticks():
    """One slot drawing GEOM A, then B, then A (Leviathan's flipbook): a family each, one node each, each shown
    only on its own ticks."""
    pl = _placement(4, [_draw(0, (0, 0, 0), slot=2, family=0), _draw(1, (0, 0, 0), slot=2, family=1),
                        _draw(2, (0, 0, 0), slot=2, family=0)], families=2)
    a, b = P.tracks(pl, [1, 2, 3, 4])
    assert (a.family, _xs(a), b.family, _xs(b)) == (0, [0, None, 0, None], 1, [None, 0, None, None])
    assert (a.name, b.name) == ("ff9_prop_01000_00", "ff9_prop_01100_00")


def test_a_geoms_plain_and_exploded_families_number_their_nodes_on_together():
    """Shiva draws seven GEOMs both as they are and EXPLODED: two families of one GEOM, whose nodes count on
    together -- ``ff9_prop_<GEOM>_00`` the plain one's, ``_01`` and on the exploded one's -- so no two nodes share
    a name."""
    fam = P.Family(0x1000, False, 1, (), (), ())
    pl = P.Placement([fam, dataclass_replace(fam, exploded=True)], [], frames=[1, 2],
                     draws=[_draw(0, (0, 0, 0), family=0), _draw(0, (9, 0, 0), family=1),
                            _draw(0, (900, 0, 0), family=1), _draw(1, (5, 0, 0), family=1)])
    trs = P.tracks(pl, [1, 2])
    assert [(t.family, t.name) for t in trs] == [(0, "ff9_prop_01000_00"), (1, "ff9_prop_01000_01"),
                                                 (1, "ff9_prop_01000_02")]
    assert _xs(trs[1]) == [9, 5] and _xs(trs[2]) == [900, None]


def test_the_repeated_last_row_and_its_draws_are_dropped():
    """The plugin repeats its last frameIndex: the key is the FIRST row of a frame, so a draw on the repeat is on
    no key. Key frames that do not increase, or name no row, are refused."""
    pl = _placement(4, [_draw(2, (7, 0, 0)), _draw(3, (8, 0, 0))])
    pl.frames = [1, 2, 3, 3]
    (t,) = P.tracks(pl, [1, 2, 3])
    assert _xs(t) == [None, None, 7]
    assert P.key_rows(pl, [1, 2, 3]) == {0: 0, 1: 1, 2: 2}
    with pytest.raises(ValueError, match="strictly increase"):
        P.tracks(pl, [1, 3, 2])
    with pytest.raises(ValueError, match="no frame"):
        P.tracks(pl, [1, 2, 4])


def test_a_key_frame_skipped_by_the_camera_drops_its_rows_draws():
    """The camera skips a degenerate first frame (no camera to hold yet): a draw on that row is on no key."""
    pl = _placement(3, [_draw(0, (1, 0, 0)), _draw(1, (2, 0, 0))])
    (t,) = P.tracks(pl, [2, 3])
    assert _xs(t) == [2, None]


# ================================================================ CI 9: the written props, read back
#: exactly orthogonal words (a 3-4-5 rotation about z at scale 0.625), the z column normal, MIRRORED, FLATTENED
_ROT = (1536, -2048, 0, 2048, 1536, 0, 0, 0, 0)


def _r9(z):
    return _ROT[:8] + (z,)


def _poses_world(flat=None):
    """One linked slot drawing a no-cull ring on rows 1-3: plain (z 4096), MIRRORED (z -4096), FLATTENED (z 0, or
    the words ``flat``), each at its own translation; row 0 draws nothing."""
    w = TI.World([TI.ring()])
    lay = {}
    for row, (r9, t) in {1: (_r9(4096), (100, -200, 300)), 2: (_r9(-4096), (-400, 250, -90)),
                         3: (flat or _r9(0), (60, 70, 80))}.items():
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": M(t, r9), "slots": [(4, 0)]},
                    {"packets": w.packets(0, t, row=row, r9=r9)}]
    return w, w.cast(lay)


def test_the_written_trs_rebuilds_each_draws_matrix_mirror_and_flattened_axis_included():
    """Each key's node translation, rotation and scale rebuild the draw's matrix in the view frame
    (``Rx M Rx``, ``view_point(t)``) within 1e-6: a mirror is one negative scale (det < 0) -- on a node of its own
    (THE MIRROR LAW) -- a flattened axis a zero scale."""
    w, cap = _poses_world()
    pl, trs, keys, gltf, blob = _document(cap)
    assert [d.tier for d in pl.draws] == ["T1"] * 3
    assert [(t.mirrored, [d.row for d in t.draws if d is not None]) for t in trs] == [(False, [1, 3]), (True, [2])]
    doc = Doc(gltf, blob)
    dets = {}
    for t in trs:
        node = doc.node(t.name)
        for k, d in enumerate(t.draws):
            if d is None:
                continue
            words = d.block[0]
            want = F.view_rotation([[words[3 * i + j] / ONE for j in range(3)] for i in range(3)])
            got = doc.local(node, keys[k].frame)
            assert max(abs(got[i][j] - want[i][j]) for i in range(3) for j in range(3)) < 1e-6
            assert max(abs(got[i][3] - F.view_point(words[9:12])[i]) for i in range(3)) < 1e-6
            r = [row[:3] for row in got[:3]]
            dets[d.row] = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
                           - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
                           + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
            assert P.pose(words)[3] < 1e-12                # exactly orthogonal words: the decomposition is exact
    assert dets[1] > 0 and dets[2] < 0 and abs(dets[3]) < 1e-9
    plain, mirror = (doc.node(t.name) for t in trs)
    assert sorted(doc.value(plain, "scale", keys[3].frame)) == pytest.approx([0.0, 0.625, 0.625])
    assert sum(1 for c in doc.value(mirror, "scale", keys[2].frame) if c < 0) == 1


def test_hidden_keys_and_the_static_scale_are_zero_with_translation_and_rotation_held():
    """Before its first draw a node is hidden at scale 0 -- and so is its static scale (a viewer that does not
    play the animation shows nothing at the origin); its translation and rotation hold the nearest shown draw's
    (here the first: nothing before it)."""
    _w, cap = _poses_world()
    _pl, trs, keys, gltf, blob = _document(cap)
    t = trs[0]                                              # the plain track: rows 1 and 3
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    assert gltf["nodes"][node]["scale"] == [0.0, 0.0, 0.0]
    assert doc.value(node, "scale", keys[0].frame) == [0.0, 0.0, 0.0]
    for path in ("translation", "rotation"):
        assert doc.value(node, path, keys[0].frame) == pytest.approx(doc.value(node, path, keys[1].frame))
    assert gltf["nodes"][node]["translation"] == pytest.approx(doc.value(node, "translation", keys[1].frame))


def _hidden_between():
    """A slot drawing its ring on rows 1-2 and 5, nothing on 3-4 (six rows): the node hides, then returns."""
    w = TI.World([TI.ring()])
    cams = PS.cams(6)                                       # six rows: this cast's own cameras
    pos = [v[:3] for v in P.record_positions(w.records[0])]
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(t), "slots": [(4, 0)]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, t)], pos, w.faces(0))}]
           for row, t in {1: (0, 0, 0), 2: (0, 0, 0), 5: (40, 0, 0)}.items()}
    return w, w.cast(lay, n=6)


def test_each_track_keys_on_its_own_change_keys_from_the_first_key_frame_to_the_last():
    """A track's samplers share ONE input of its own: strictly increasing, from the first key frame to the last,
    holding only the keys where something changes -- and held STEP it gives every key's value (scale 0 on the
    hidden keys, the draw's own on the shown)."""
    _w, cap = _hidden_between()
    pl, (t,), keys, gltf, blob = _document(cap)
    assert [d.row for d in pl.draws] == [1, 2, 5]
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    mine = [c for c in doc.an["channels"] if c["target"].get("node") == node]
    inputs = {doc.an["samplers"][c["sampler"]]["input"] for c in mine}
    assert len(inputs) == 1 and len(mine) == 3
    times = [v[0] for v in doc.dec(inputs.pop())]
    assert all(b > a for a, b in zip(times, times[1:]))
    assert times[0] == pytest.approx(F.frame_time(keys[0].frame)) and times[-1] == pytest.approx(F.frame_time(keys[-1].frame))
    # frames 1..6: hidden, shown, (held), hidden, (held), moved -- change keys 1, 2, 4, 6 (6 also the last)
    assert [round(x * F.FPS) for x in times] == [1, 2, 4, 6]
    assert [doc.value(node, "scale", k.frame) == [0.0, 0.0, 0.0] for k in keys] == [True, False, False, True,
                                                                                     True, False]
    assert doc.value(node, "translation", keys[5].frame)[0] == pytest.approx(0.40)


def _mixed_world():
    """A GEOM of culled FT3 faces and no-cull FT4 faces, drawn by a linked slot on row 1."""
    tri = PS.ring(4, kind="FT3", r0=300, r1=700)
    quad = PS.ring(4, kind="FT4", r0=900, r1=1300, no_cull=True)
    n = len(tri[0])
    verts = tri[0] + quad[0]
    faces = tri[1] + [(k, tuple(i + n for i in v), nc) for k, v, nc in quad[1]]
    w = TI.World([(verts, faces)])
    return w, w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                          {"packets": w.packets(0, row=1)}]})


def test_double_sided_follows_the_cull_class_and_the_winding_is_reversed():
    """Culled faces are one primitive on ``ff9_prop_cull`` (single-sided), no-cull faces another on
    ``ff9_prop_nocull`` (double-sided), grey placeholders; each triangle is THE WINDING RULE's: (a, b, c) as
    (a, c, b), a Z-order quad (c0, c1, c2, c3) as (c0, c2, c1) and (c1, c2, c3). Indices are UNSIGNED_SHORT; no
    NORMAL is written."""
    w, cap = _mixed_world()
    pl, (t,), _keys, gltf, blob = _document(cap)
    doc = Doc(gltf, blob)
    prims = doc.prims(doc.node(t.name))
    mats = [gltf["materials"][p["material"]] for p in prims]
    assert [(m["name"], m["doubleSided"]) for m in mats] == [("ff9_prop_cull", False), ("ff9_prop_nocull", True)]
    for m in mats:
        assert m["pbrMetallicRoughness"] == {"baseColorFactor": [0.6, 0.6, 0.6, 1.0], "metallicFactor": 0.0,
                                             "roughnessFactor": 1.0}
        assert m["extras"]["ff9_placeholder"] is True
    fam = pl.families[t.family]
    want = {False: [], True: []}
    for f, cs in zip(fam.faces, fam.corners):
        if len(cs) == 3:
            want[bool(f.get("no_cull"))].append((cs[0], cs[2], cs[1]))
        else:
            want[bool(f.get("no_cull"))] += [(cs[0], cs[2], cs[1]), (cs[1], cs[2], cs[3])]
    for p, nc in zip(prims, (False, True)):
        flat = [v[0] for v in doc.dec(p["indices"])]
        assert [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)] == want[nc]
        assert gltf["accessors"][p["indices"]]["componentType"] == _gltf_io.UNSIGNED_SHORT
        assert set(p["attributes"]) == {"POSITION"} and p["mode"] == 4
    pos = doc.dec(prims[0]["attributes"]["POSITION"])
    assert _close(pos, [F.view_point(v) for v in pl.bases[t.family]], 1e-6)


def _two_families():
    """GEOM A (a ring of eight) drawn twice a row -- an unlinked copy, found through T2 by the linked one after
    it -- and GEOM B (a ring of five, smaller) once, linked, on rows 1 and 2."""
    w = TI.World([TI.ring(), TI.ring(5, r0=300, r1=600)])
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M((-1500, 0, 0))},
                 {"packets": w.packets(0, (-1500, 0, 0), row=row)},
                 {"gap": PS.SEPARATOR}, {"matrix": M((1500, 0, 0)), "slots": [(4, 0)]},
                 {"packets": w.packets(0, (1500, 0, 0), row=row)},
                 {"gap": PS.SEPARATOR}, {"matrix": M((0, 1500, 0)), "slots": [(5, 1)]},
                 {"packets": w.packets(1, (0, 1500, 0), row=row)}]
           for row in (1, 2)}
    return w, w.cast(lay)


def test_one_mesh_per_family_and_each_node_wears_its_own_familys():
    """Two families, three nodes: ONE mesh per family (A's two copies share theirs), each node wearing its OWN
    family's -- the mesh names its GEOM and holds that family's base positions."""
    w, cap = _two_families()
    pl, trs, _keys, gltf, blob = _document(cap)
    assert sorted((t.geom, t.shown) for t in trs) == [(w.bases[0], 2), (w.bases[0], 2), (w.bases[1], 2)]
    doc = Doc(gltf, blob)
    worn = {}
    for t in trs:
        mi = gltf["nodes"][doc.node(t.name)]["mesh"]
        worn.setdefault(t.family, set()).add(mi)
        mesh = gltf["meshes"][mi]
        assert mesh["extras"]["ff9_geom"] == "%#x" % t.geom
        pos = doc.dec(mesh["primitives"][0]["attributes"]["POSITION"])
        assert _close(pos, [F.view_point(v) for v in pl.bases[t.family]], 1e-6)
    assert sorted(len(s) for s in worn.values()) == [1, 1] and len(set.union(*worn.values())) == 2
    assert sum(1 for m in gltf["meshes"] if m["name"].startswith("ff9_prop_")) == 2


def _mixed_exploded_world():
    """U (a triangle: the delta's teacher) and X: a fan of six CULLED triangles round a shared centre plus a
    NO-CULL quad on two rim vertices -- exploded, its 22 corners are not its 9 vertices. X's records: its corner
    expansion, then two snapshots 200 units further along x each."""
    tri = ([(0, 0, 0), (900, 0, 0), (0, 900, 0)], [("FT3", (0, 1, 2), True)])
    rim = [(round(1100 * math.cos(math.pi * k / 3)), round(1100 * math.sin(math.pi * k / 3)), 0) for k in range(6)]
    out = [(round(1600 * math.cos(math.pi * k / 3)), round(1600 * math.sin(math.pi * k / 3)), 0) for k in (0, 1)]
    faces = [("FT3", (0, 1 + k, 1 + (k + 1) % 6), False) for k in range(6)] + [("FT4", (1, 2, 7, 8), True)]
    w = TI.World([tri, ([(0, 0, 0)] + rim + out, faces)])
    x = w.bases[1]
    first = PS.container_positions(w.blob, x, exploded=True)
    snaps = [[(a + 200 * s, b, c) for a, b, c in first] for s in range(3)]
    recs = [w.records[0]] + [PS.record(w.blob, x, enc=PS.enc_of(w.blob, x), positions=p, exploded=True)
                             for p in snaps]
    return w, recs, snaps


def test_an_exploded_family_of_both_cull_classes_carries_its_morph_targets_on_both_primitives():
    """The morph targets are the MESH's: an exploded family whose faces split into a culled and a no-cull
    primitive carries every target on both (the same deltas), so either half of a drawn snapshot moves."""
    w, recs, snaps = _mixed_exploded_world()
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(5)
    named = {1: 1, 2: 2, 3: 3, 4: 3}                             # row -> the record its slot names
    shows = {1: 0, 2: 0, 3: 1, 4: 2}                             # row -> the snapshot it draws (a row late)
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, named[row])]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}]
           for row in named}
    pl, (t,), keys, gltf, blob = _document(PS.arena_cast(w.blob, recs, lay, n=5))
    assert [(d.row, d.record) for d in pl.draws] == [(1, 1), (2, 1), (3, 2), (4, 3)]
    assert pl.families[t.family].exploded
    doc = Doc(gltf, blob)
    prims = doc.prims(doc.node(t.name))
    assert [gltf["materials"][p["material"]]["name"] for p in prims] == ["ff9_prop_cull", "ff9_prop_nocull"]
    base = doc.dec(prims[0]["attributes"]["POSITION"])
    for p in prims:
        assert len(p.get("targets") or ()) == 2
        for ti, snap in enumerate((snaps[1], snaps[2])):
            got = [[b[i] + d[i] for i in range(3)] for b, d in zip(base, doc.dec(p["targets"][ti]["POSITION"]))]
            assert _close(got, [F.view_point(q) for q in snap], 1e-5)
    assert [doc.value(doc.node(t.name), "weights", k.frame) for k in keys] == [[0, 0], [0, 0], [0, 0], [1, 0],
                                                                                 [0, 1]]


def test_the_view_only_stamp_marks_the_prop_nodes_and_the_sidecar_reads_the_stamped_names():
    """``cast_document`` stamps the props view-only like the rest (their node and mesh names carry the mark); the
    sidecar block names each node as the document does AFTER the stamp, and refuses names read before it."""
    _w, cap = _poses_world()
    pl, trs, _keys, gltf, _blob = _document(cap)
    assert F.is_view_only(gltf)
    stamped = [t.name + G.VIEW_NAME_MARK for t in trs]
    assert len(stamped) == 2 and set(stamped) <= {n.get("name") for n in gltf["nodes"]}
    assert all(G.VIEW_NAME_MARK in m["name"] for m in gltf["meshes"])
    root = next(n for n in gltf["nodes"] if n.get("name") == P.ROOT_NODE)
    assert root["extras"]["view_only"] is True and "translation" not in root and "scale" not in root
    block = P.manifest_block(pl, trs, gltf)
    assert list(block["nodes"]) == stamped
    assert [block["nodes"][n]["mirrored"] for n in stamped] == [False, True]
    raw = json.loads(json.dumps(gltf))
    for n in raw["nodes"]:
        n["name"] = n.get("name", "").replace(G.VIEW_NAME_MARK, "")
    with pytest.raises(ValueError, match="after the stamp"):
        P.manifest_block(pl, trs, raw)


def test_the_node_extras_and_the_sidecar_give_each_nodes_draws_slots_and_twins():
    """A node's extras and its sidecar entry say what it holds: its GEOM and that GEOM's TWINS (an identical
    block nothing parted), the keys it is SHOWN on (2 of 4: not its key count), and the slot linked at its
    draws."""
    blk = PS.geom_block([TI.ring()])
    blob, (a, b) = PS.container([(2, [blk, blk])])
    rec = PS.record(blob, b, enc=PS.enc_of(blob, b))
    cams = PS.cams(4)
    pk = {row: PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], PS.container_positions(blob, b),
                               PS.geom_faces(blob, b)) for row in (1, 3)}
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": pk[row]}] for row in (1, 3)}
    pl, trs, keys, gltf, _blob = _document(PS.arena_cast(blob, [rec], lay))
    (t,) = trs
    assert (len(keys), t.shown, pl.families[t.family].twins) == (4, 2, (b,))
    stamped = t.name + G.VIEW_NAME_MARK
    node = next(n for n in gltf["nodes"] if n.get("name") == stamped)
    assert {k: node["extras"][k] for k in ("ff9_geom", "ff9_twins", "ff9_exploded", "ff9_mirrored", "ff9_slots",
                                           "ff9_draws")} == {
        "ff9_geom": "%#x" % a, "ff9_twins": ["%#x" % b], "ff9_exploded": False, "ff9_mirrored": False,
        "ff9_slots": [4], "ff9_draws": 2}
    block = P.manifest_block(pl, trs, gltf)
    assert block["nodes"] == {stamped: {"geom": "%#x" % a, "twins": ["%#x" % b], "bones": 1, "exploded": False,
                                        "targets": 0, "draws": 2, "slots": [4], "mirrored": False}}


def test_an_exploded_family_writes_a_morph_target_per_snapshot_and_one_hot_step_weights():
    """An exploded slot names snapshots 1, 2, 3, 3, 1 on rows 1-5 and each row draws the one named a row before
    (row 1: its own, the corner expansion = the base). The family's mesh is the corner expansion; a morph
    target per distinct snapshot placed other than the base, its deltas exact; the node's weights one-hot on
    the snapshot drawn (all 0 on the base), keyed only where they change."""
    w, recs, snaps = TI._exploded_world()                       # records 1-3: snapshots 0 (the base), 1, 2
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(6)
    named = {1: 1, 2: 2, 3: 3, 4: 3, 5: 1}                       # row -> the record its slot names
    shows = {1: 0, 2: 0, 3: 1, 4: 2, 5: 2}                       # row -> the snapshot it draws (a row late)
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, named[row])]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}]
           for row in named}
    cap = PS.arena_cast(w.blob, recs, lay, n=6)
    pl, (t,), keys, gltf, blob = _document(cap)
    assert [(d.row, d.record, d.lag) for d in pl.draws] == [(1, 1, 0), (2, 1, 1), (3, 2, 1), (4, 3, 1), (5, 3, 1)]
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    (prim,) = doc.prims(node)
    base = doc.dec(prim["attributes"]["POSITION"])
    assert _close(base, [F.view_point(p) for p in snaps[0]], 1e-6)
    assert len(prim["targets"]) == 2 and gltf["meshes"][gltf["nodes"][node]["mesh"]]["weights"] == [0.0, 0.0]
    for ti, snap in enumerate((snaps[1], snaps[2])):
        delta = doc.dec(prim["targets"][ti]["POSITION"])
        assert _close(delta, [[2.0 * (ti + 1), 0.0, 0.0]] * len(base), 1e-6)       # 200 units along x a snapshot
        got = [[b[i] + d[i] for i in range(3)] for b, d in zip(base, delta)]
        assert _close(got, [F.view_point(p) for p in snap], 1e-5)
    assert [doc.value(node, "weights", k.frame) for k in keys] == [[0, 0], [0, 0], [0, 0], [1, 0], [0, 1], [0, 1]]
    times, _vals = doc.tracks[(node, "weights")]
    assert [round(x * F.FPS) for x in times] == [1, 2, 4, 5, 6]     # change keys only, plus the first and the last
    block = P.manifest_block(pl, [t], gltf)
    assert list(block["nodes"].values())[0]["targets"] == 2 and block["draws"]["lag1"] == 4


def test_a_hidden_key_holds_the_morph_weights_with_the_pose():
    """Hidden between two draws of one snapshot, a node holds its weights (as it holds T and R): the scale alone
    hides it, and nothing is keyed again when it returns on the same snapshot."""
    w, recs, snaps = TI._exploded_world()
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(7)
    named = {1: 1, 2: 2, 3: 2, 5: 2}                            # row 4 draws nothing; row 5 draws its own (no lag)
    shows = {1: 0, 2: 0, 3: 1, 5: 1}
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, named[row])]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}]
           for row in named}
    pl, (t,), keys, gltf, blob = _document(PS.arena_cast(w.blob, recs, lay, n=7))
    assert [(d.row, d.record) for d in pl.draws] == [(1, 1), (2, 1), (3, 2), (5, 2)]
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    assert [doc.value(node, "weights", k.frame) for k in keys] == [[0]] * 3 + [[1]] * 4
    assert [doc.value(node, "scale", k.frame) == [0.0] * 3 for k in keys] == [True, False, False, False, True,
                                                                               False, True]
    times, _vals = doc.tracks[(node, "weights")]
    assert [round(x * F.FPS) for x in times] == [1, 2, 4, 5, 6, 7]  # frame 5, hidden: its scale alone changes


def test_a_draw_on_the_repeated_last_row_is_counted_off_the_keys_and_disclosed():
    """The plugin repeats its last frameIndex: a draw on that row is on no key -- not written, counted
    ``off_keys`` in the sidecar, and disclosed."""
    _w, cap = _poses_world()
    cap.camera[3] = dict(cap.camera[3], frame=cap.camera[2]["frame"])
    pl, trs, keys, gltf, _blob = _document(cap)
    assert len(keys) == 3 and len(pl.draws) == 3
    block = P.manifest_block(pl, trs, gltf)
    assert (block["draws"]["written"], block["draws"]["off_keys"]) == (2, 1)
    assert any(s.startswith("1 draw(s) on a row that is no key frame") for s in block["disclosures"])
    assert not any("flattened" in s for s in block["disclosures"])      # the flattened draw was the one dropped


def _two_bone_world():
    """A two-bone GEOM (four quads, eight vertices a bone), its bone block and each vertex's bone."""
    verts = [p for b in range(2) for p in TI._quad(0, 0, 100) + TI._quad(150, -60, 100)]
    faces = [("FT4", tuple(range(4 * f, 4 * f + 4)), True) for f in range(4)]
    w = TI.World([(verts, faces, [8, 8])], bones={0: 2})
    block = [(_r9(2560), (-400, 0, 0)), (IDENT, (500, 120, 0))]          # exactly orthogonal words: exact poses
    return w, verts, block, [0] * 8 + [1] * 8


def test_a_multi_bone_family_is_a_skin_of_flat_joints_under_its_track_node():
    """A two-bone GEOM linked at its block's first matrix: the track node holds the mesh and a skin whose joints
    are its flat children (one per bone, each keyed with its bone's matrix), identity inverse binds,
    bone-local positions, each vertex on its run's bone -- so each written vertex lands where the plugin drew
    it: ``view_point(R_b p + t_b)``. Hidden, the track node's scale is 0 -- and its joints hold their pose
    (the track node's scale alone hides them)."""
    w, verts, block, bones = _two_bone_world()
    cap = w.cast({2: [{"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(4, 0)]},
                      {"packets": w.packets(0, row=2, block=block, bones=bones)}]})
    pl, (t,), keys, gltf, blob = _document(cap)
    (d,) = pl.draws
    assert len(d.block) == 2
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    skin = gltf["skins"][gltf["nodes"][node]["skin"]]
    assert skin["skeleton"] == node and gltf["nodes"][node]["children"] == skin["joints"]
    assert [gltf["nodes"][j]["name"] for j in skin["joints"]] == [t.name + "_b00", t.name + "_b01"]
    ibm = doc.dec(skin["inverseBindMatrices"])
    assert all(list(m) == [1.0 if r == c else 0.0 for c in range(4) for r in range(4)] for m in ibm)
    (prim,) = doc.prims(node)
    pos = doc.dec(prim["attributes"]["POSITION"])
    jts = [j[0] for j in doc.dec(prim["attributes"]["JOINTS_0"])]
    assert jts == bones and all(list(x) == [1.0, 0.0, 0.0, 0.0] for x in doc.dec(prim["attributes"]["WEIGHTS_0"]))
    f = keys[2].frame
    for p, j, v in zip(pos, jts, verts):
        r9, tb = block[j]
        nat = [sum(r9[3 * a + c] / ONE * v[c] for c in range(3)) + tb[a] for a in range(3)]
        assert _apply(doc.world(skin["joints"][j], f), p) == pytest.approx(F.view_point(nat), abs=1e-5)
    assert doc.value(node, "scale", keys[1].frame) == [0.0, 0.0, 0.0] and doc.value(node, "scale", f) == [1, 1, 1]
    for j in skin["joints"]:
        for path in ("translation", "rotation", "scale"):
            assert doc.value(j, path, keys[1].frame) == pytest.approx(doc.value(j, path, f))


def test_a_multi_bone_track_nodes_static_scale_is_one_and_its_keyed_scale_hides_it():
    """THE ARMATURE LAW: Blender 5.1's importer puts a skinned prop's armature object on its track node and divides
    each bone's length by that object's largest STATIC scale -- at 0, Import Cast failed for the whole cast
    (ZeroDivisionError). So a multi-bone track node's static scale is 1 while a one-bone node's stays 0, and the
    multi-bone node is still hidden where it is not drawn: its keyed scale is 0 there, every skinned vertex at one
    point of the world, and 1 where it is drawn."""
    w, verts, block, bones = _two_bone_world()
    cap = w.cast({2: [{"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(4, 0)]},
                      {"packets": w.packets(0, row=2, block=block, bones=bones)}]})
    _pl, (t,), keys, gltf, blob = _document(cap)
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    assert gltf["nodes"][node]["scale"] == [1.0, 1.0, 1.0]
    joints = gltf["skins"][gltf["nodes"][node]["skin"]]["joints"]
    (prim,) = doc.prims(node)
    pos = doc.dec(prim["attributes"]["POSITION"])
    jts = [j[0] for j in doc.dec(prim["attributes"]["JOINTS_0"])]

    def skinned(frame):
        """glTF's skinning: each vertex through its joint's world, the track node (the joints' parent) included."""
        return [_apply(doc.world(joints[j], frame), p) for p, j in zip(pos, jts)]
    hidden, shown = keys[1].frame, keys[2].frame
    assert doc.value(node, "scale", hidden) == [0.0, 0.0, 0.0] and doc.value(node, "scale", shown) == [1, 1, 1]
    assert len({tuple(round(c, 9) for c in p) for p in skinned(hidden)}) == 1          # collapsed: not drawn
    assert len({tuple(round(c, 6) for c in p) for p in skinned(shown)}) == len(verts)
    _w, one = _poses_world()                                              # CONTROL: a one-bone node keeps static 0
    _pl, trs1, _k, g1, _b = _document(one)
    assert all(next(n for n in g1["nodes"] if n.get("name") == x.name + G.VIEW_NAME_MARK)["scale"] == [0.0, 0.0, 0.0]
               for x in trs1)


def _culled_two_bone_world():
    """A two-bone GEOM of CULLED quads, four a bone, every other one wound the other way (16 vertices a bone)."""
    quads = [p for x, y in ((0, 0), (150, -60), (-200, 90), (60, 200)) for p in TI._quad(x, y, 100)]
    verts = quads + quads
    faces = [("FT4", (4 * f + 1, 4 * f, 4 * f + 3, 4 * f + 2) if f % 2 else tuple(range(4 * f, 4 * f + 4)), False)
             for f in range(8)]
    w = TI.World([(verts, faces, [16, 16])], bones={0: 2})
    return w, verts, faces, [0] * 16 + [1] * 16


def test_a_multi_bone_draw_with_a_mirrored_bone_stays_on_its_track_and_keeps_the_plain_winding():
    """THE MIRROR LAW is for ONE-bone draws. A two-bone prop drawn plain on row 1 and with bone 0 MIRRORED (x negated)
    on row 2; the plugin emits only the faces whose y-down screen cross is > 0 under the joints it draws with. The
    mirror is in the joint: the skinned mesh's node keeps a positive determinant, so no viewer turns its faces round,
    and the plain winding already follows the plugin's screen cull. Both draws are on ONE track, its mesh unwound, and
    under glTF's rule (counter-clockwise toward the eye, clockwise where the MESH node's world determinant is
    negative) the viewer's front faces are exactly the ones the game drew on each key -- which a rewound mesh turns
    round (the R5b review: 0 of 8). The draw is disclosed."""
    w, verts, faces, bones = _culled_two_bone_world()
    mirx = (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    blocks = {1: [(IDENT, (-400, 0, 0)), (IDENT, (500, 120, 0))], 2: [(mirx, (-380, 10, 0)), (IDENT, (520, 120, 0))]}
    lay, drawn = {}, {}
    for row, blk in blocks.items():
        scr = P.project(TI.CAMS[row], tuple((*r9, *t) for r9, t in blk), bones, verts)
        drawn[row] = [i for i, (_k, v, _nc) in enumerate(faces) if P._cross([scr[c] for c in v]) > 0]
        assert 3 <= len(drawn[row]) < len(faces)
        lay[row] = [{"gap": PS.SEPARATOR}, {"block": blk, "at": 0, "slots": [(4, 0)]},
                    {"packets": w.packets(0, row=row, block=blk, bones=bones, only=drawn[row])}]
    bone1 = {row: [i for i in drawn[row] if i >= 4] for row in drawn}               # faces 4-7 ride bone 1
    assert bone1[1] == bone1[2] and drawn[1] != drawn[2]                               # bone 0's mirror swaps its own
    pl, trs, keys, gltf, blob = _document(w.cast(lay))
    assert [(d.row, len(d.block), P.mirrored(d)) for d in pl.draws] == [(1, 2, False), (2, 2, False)]
    assert P._det(pl.draws[1].block[0]) < 0
    (t,) = trs
    assert not t.mirrored and [d.row for d in t.draws if d is not None] == [1, 2]
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    mesh = gltf["meshes"][gltf["nodes"][node]["mesh"]]
    assert "_mirrored" not in mesh["name"] and gltf["nodes"][node]["extras"]["ff9_mirrored"] is False
    joints = gltf["skins"][gltf["nodes"][node]["skin"]]["joints"]
    (prim,) = mesh["primitives"]
    pos = doc.dec(prim["attributes"]["POSITION"])
    jts = [j[0] for j in doc.dec(prim["attributes"]["JOINTS_0"])]
    idx = [i[0] for i in doc.dec(prim["indices"])]
    tris = [idx[k:k + 3] for k in range(0, len(idx), 3)]
    for row in (1, 2):
        f = keys[row].frame
        world = [_apply(doc.world(joints[j], f), p) for p, j in zip(pos, jts)]
        m = doc.world(node, f)
        det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
               + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
        eye = doc.value(doc.node(GLB.CAMERA_NODE), "translation", f)
        front = []
        for a, b, c in tris:
            u = [world[b][i] - world[a][i] for i in range(3)]
            v = [world[c][i] - world[a][i] for i in range(3)]
            nrm = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            front.append((sum(nrm[i] * (eye[i] - world[a][i]) for i in range(3)) > 0) != (det < 0))
        assert det > 0 and front == [k in drawn[row] for k in range(len(faces)) for _ in (0, 1)], row
    say = P.manifest_block(pl, trs, gltf)["disclosures"]
    assert any(s.startswith("1 multi-bone draw(s) hold a MIRRORED bone") for s in say)
    assert not any(" draw(s) are MIRRORED" in s for s in say)


def test_a_placement_with_no_track_writes_the_props_root_without_children(tmp_path):
    """glTF 2.0's ``node.children`` has at least one item: a capture whose props place nothing on a key (here a slot
    linked to a matrix on rows 1-2 that emitted no packet) writes the root ``ff9_cast_props`` bare, no node carries
    an empty ``children``, and the sidecar says the cast holds no prop -- never that its props are placeholders."""
    w = TI.World([TI.ring()])
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M((0, 0, 0)), "slots": [(4, 0)]}] for row in (1, 2)}
    res = CAST.export_cast(CAP.write(w.cast(lay), tmp_path / "ef999_r0_player.ff9cast"))
    gltf, _blob = _gltf_io.read_glb(res["glb"])
    (root,) = [n for n in gltf["nodes"] if n.get("name", "").replace(G.VIEW_NAME_MARK, "") == P.ROOT_NODE]
    assert "children" not in root and all(n.get("children", [0]) for n in gltf["nodes"])
    assert res["props"]["nodes"] == 0 and res["props"]["heads"] == 2
    side = MAN.loads(res["view"].read_text(encoding="utf-8"))["props"]
    assert side["nodes"] == {} and side["disclosures"][0] == "no prop draw is placed on a key frame: the cast holds no prop"
    assert not any("placeholder" in s for s in side["disclosures"])


def test_a_multi_bone_prop_beside_the_creature_appends_its_skin_after_the_creatures():
    """With the creature, a multi-bone prop's skin comes AFTER the creature's: ``skins[0]`` (and every skin and
    node before the props) is the creature's still, the prop's track node naming the appended skin."""
    from tests import test_summon_view_creature as TCR
    w, _verts, block, bones = _two_bone_world()
    cap = w.cast({2: [{"gap": PS.SEPARATOR}, {"creature": True}, {"gap": PS.SEPARATOR},
                      {"block": block, "at": 0, "slots": [(4, 0)]},
                      {"packets": w.packets(0, row=2, block=block, bones=bones)}]}, nb=3)
    mdl, _owner = TCR.model()
    keys = CAM.camera_track(cap.camera)[0]
    track = CR.bake(cap, [k.frame for k in keys], mdl)
    bare, _b = GLB.cast_document(keys, effect=999, creature=CR.attach(mdl, track))
    pl, (t,), _k, gltf, _blob = _document(cap, creature=CR.attach(mdl, track))
    assert [len(d.block) for d in pl.draws] == [2]
    n_skins = len(bare["skins"])
    assert gltf["skins"][:n_skins] == bare["skins"] and len(gltf["skins"]) == n_skins + 1
    assert gltf["nodes"][:len(bare["nodes"])] == bare["nodes"]
    node = next(n for n in gltf["nodes"] if n.get("name") == t.name + G.VIEW_NAME_MARK)
    assert node["skin"] == n_skins and gltf["skins"][n_skins]["skeleton"] == gltf["nodes"].index(node)


def test_props_follow_the_creature_whose_node_mesh_and_skin_indices_hold():
    """With a creature, the props come after it and the camera: the creature's nodes, meshes and ``skins[0]`` are
    the same with props as without, the root ``ff9_cast_props`` is the scene's last root, and the camera and the
    creature still share ONE time input (the props keying on their own)."""
    from tests import test_summon_view_creature as TCR
    w = TI.World([TI.ring()])
    lay = {row: [{"gap": PS.SEPARATOR}, {"creature": True}, {"gap": PS.SEPARATOR},
                 {"matrix": M((0, 900, 0)), "slots": [(4, 0)]}, {"packets": w.packets(0, (0, 900, 0), row=row)}]
           for row in (1, 2)}
    cap = w.cast(lay, nb=3)
    mdl, _owner = TCR.model()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    track = CR.bake(cap, frames, mdl)
    bare, _b = GLB.cast_document(keys, effect=999, creature=CR.attach(mdl, track))
    pl, trs, _k, gltf, blob = _document(cap, creature=CR.attach(mdl, track))
    n_nodes, n_meshes = len(bare["nodes"]), len(bare["meshes"])
    assert gltf["nodes"][:n_nodes] == bare["nodes"]
    assert gltf["meshes"][:n_meshes] == bare["meshes"] and gltf["skins"][0] == bare["skins"][0]
    assert gltf["scenes"][0]["nodes"] == bare["scenes"][0]["nodes"] + [n_nodes]
    assert gltf["nodes"][n_nodes]["name"] == P.ROOT_NODE and len(trs) == 1
    doc = Doc(gltf, blob)
    props_nodes = {n_nodes} | set(gltf["nodes"][n_nodes]["children"])
    rest = [c for c in doc.an["channels"] if c["target"].get("node") not in props_nodes]
    assert len({doc.an["samplers"][c["sampler"]]["input"] for c in rest}) == 1
    assert len(rest) == 3 + 3 + 3 * 3                     # camera 3 (yfov a pointer), flight 3, three joints 3 each
    assert [c["target"]["path"] for c in doc.an["channels"] if c["target"].get("node") in props_nodes] == [
        "translation", "rotation", "scale"]


def test_the_props_channels_are_appended_after_the_cameras_and_the_creatures():
    """``glb.cast_document`` APPENDS the props' samplers and channels: the cast animation begins with exactly the
    samplers and channels of the same document without props (the camera's, then the creature's), and every prop
    channel comes after them, on a prop sampler, naming a prop node -- with the creature and without it."""
    from tests import test_summon_view_creature as TCR
    w = TI.World([TI.ring()])
    lay = {row: [{"gap": PS.SEPARATOR}, {"creature": True}, {"gap": PS.SEPARATOR},
                 {"matrix": M((0, 900, 0)), "slots": [(4, 0)]}, {"packets": w.packets(0, (0, 900, 0), row=row)}]
           for row in (1, 2)}
    cap = w.cast(lay, nb=3)
    mdl, _owner = TCR.model()
    keys = CAM.camera_track(cap.camera)[0]
    track = CR.bake(cap, [k.frame for k in keys], mdl)
    for with_creature in (True, False):                          # a fresh part a document: it becomes the document
        bare, _b = GLB.cast_document(keys, effect=999, creature=CR.attach(mdl, track) if with_creature else None)
        _pl, _trs, _k, gltf, _blob = _document(cap, creature=CR.attach(mdl, track) if with_creature else None)
        was, an = bare["animations"][0], gltf["animations"][0]
        n_s, n_c = len(was["samplers"]), len(was["channels"])
        assert n_s and an["samplers"][:n_s] == was["samplers"] and an["channels"][:n_c] == was["channels"]
        root = next(i for i, n in enumerate(gltf["nodes"]) if n.get("name") == P.ROOT_NODE)
        props_nodes = set(gltf["nodes"][root]["children"])
        assert len(an["channels"]) > n_c and all(c["sampler"] >= n_s and c["target"]["node"] in props_nodes
                                                 for c in an["channels"][n_c:])


def test_a_capture_with_no_creature_exports_the_camera_and_the_props(tmp_path):
    """Exported end to end with no creature: the camera, then the props root and its nodes; the sidecar's
    ``props`` block validates; the result says what was written."""
    _w, cap = _poses_world()
    res = CAST.export_cast(CAP.write(cap, tmp_path / "ef999_r0_player.ff9cast"))
    gltf, _blob = _gltf_io.read_glb(res["glb"])
    names = [n.get("name", "").replace(G.VIEW_NAME_MARK, "") for n in gltf["nodes"]]
    assert names == [GLB.CAMERA_NODE, P.ROOT_NODE] + ["ff9_prop_%05x_%02d" % (_w.bases[0], k) for k in (0, 1)]
    assert gltf["scenes"][0]["nodes"] == [0, 1] and "skins" not in gltf
    side = MAN.loads(res["view"].read_text(encoding="utf-8"))
    # R5c S6: the export's default writes the props' LOOK (props version 2); --no-look (look=False) R5b's version 1
    assert side["props"]["draws"]["written"] == 3 and side["props"]["version"] == P.PROPS_VERSION_LOOK
    assert list(side["props"]["nodes"]) == [gltf["nodes"][2]["name"], gltf["nodes"][3]["name"]]
    assert res["props"] == {"nodes": 2, "families": 1, "written": 3, "identified": 3, "heads": 3, "with_polys": 3,
                            "unidentified": 0, "disclosures": len(side["props"]["disclosures"])}
    assert res["props"]["disclosures"] >= 3                 # the grey faces, MIRRORED, flattened
    assert res["creature"] is None and any("camera only" in n for n in res["notes"])
    assert not any(n.startswith("no props") for n in res["notes"])
    grey = CAST.export_cast(CAP.write(cap, tmp_path / "nl" / "ef999_r0_player.ff9cast"), look=False)
    side = MAN.loads(grey["view"].read_text(encoding="utf-8"))
    assert side["props"]["version"] == P.PROPS_VERSION and "look" not in side["props"] and grey["look"] is None
    assert side["props"]["disclosures"][0] == P.PLACEHOLDER_LINE    # the placeholder look, MIRRORED, flattened


def test_an_export_without_the_prop_tables_says_how_to_get_them_and_props_false_skips_them(tmp_path):
    from tests import _sfxcast_synth as SY
    cap = CAP.build(SY.result(SY.orbit_rows(6)), container_sha256="ab" * 32, container_source="s",
                    kit_version="t")
    path = CAP.write(cap, tmp_path / "ef227_r0_player.ff9cast")
    res = CAST.export_cast(path)
    assert res["props"] is None and any(n.startswith("no props: the capture was made without props")
                                        for n in res["notes"])
    assert "props" not in json.loads(res["view"].read_text(encoding="utf-8"))
    old = CAP.Capture(dict(cap.manifest, minor=1), cap.camera)
    assert "an older capture" in CAST.props_note(old)
    _w, pcap = _poses_world()
    res = CAST.export_cast(CAP.write(pcap, tmp_path / "ef999_r0_player.ff9cast"), props=False)
    assert res["props"] is None and not any("props" in n for n in res["notes"])
    gltf, _blob = _gltf_io.read_glb(res["glb"])
    assert P.ROOT_NODE not in [n.get("name") for n in gltf["nodes"]]


def test_a_placement_that_fails_is_a_cast_error_that_names_the_way_out(tmp_path, monkeypatch):
    _w, cap = _poses_world()
    path = CAP.write(cap, tmp_path / "ef999_r0_player.ff9cast")

    def broken(_cap, **_kw):
        raise ValueError("a broken table")
    monkeypatch.setattr(P, "place", broken)
    with pytest.raises(CAST.CastError, match="a broken table -- export without props"):
        CAST.export_cast(path)


def test_props_that_cannot_be_written_are_a_cast_error_that_names_the_way_out(tmp_path, monkeypatch):
    """Placed but refused by ``attach`` (inside ``glb.cast_document``): a CastError too, not a raw ValueError."""
    _w, cap = _poses_world()
    path = CAP.write(cap, tmp_path / "ef999_r0_player.ff9cast")

    def broken(*_a, **_kw):
        raise ValueError("a broken mesh")
    monkeypatch.setattr(P, "attach", broken)
    with pytest.raises(CAST.CastError, match="could not be written: a broken mesh -- export without props"):
        CAST.export_cast(path)


def test_the_placements_notes_join_the_casts_notes(tmp_path):
    """What the join noted (here: a record that fits no container GEOM) reaches the export's notes and the
    sidecar's, beside the camera's."""
    w = TI.World([TI.ring()])
    good = w.records[0]
    bad = dict(good, pool=good["pool"] + good["pool"][:24], nv=[good["nv"][0] + 3])
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": w.packets(0, row=row)}]
           for row in (1, 2)}
    res = CAST.export_cast(CAP.write(PS.arena_cast(w.blob, [good, bad], lay), tmp_path / "ef999_r0_player.ff9cast"))
    noted = [n for n in res["notes"] if "fits none" in n]
    assert len(noted) == 1 and noted[0].startswith("record 1 ")
    assert res["props"]["written"] == 2
    assert noted[0] in MAN.loads(res["view"].read_text(encoding="utf-8"))["notes"]


def test_the_props_must_be_placed_on_the_cameras_frames():
    _w, cap = _poses_world()
    keys = CAM.camera_track(cap.camera)[0]
    pl = P.place(cap)
    frames = [k.frame for k in keys][1:]
    trs = P.tracks(pl, frames)
    with pytest.raises(ValueError, match="other frames"):
        GLB.cast_document(keys, effect=1, props=functools.partial(P.attach, pl=pl, trs=trs, key_frames=frames))
    with pytest.raises(ValueError, match="other key frames"):
        P.attach({"nodes": []}, _gltf_io.GltfBuffer(), pl, trs, [k.frame for k in keys])


def test_the_look_seam_splits_a_vertex_by_its_corner_key():
    """THE LOOK SEAM under THE FIRST-KEY LAW (R5c): a vertex takes the key of the FIRST corner using it, in place, and
    only a later corner of another key goes on a copy (the texture binding's uv / colour split). The mixed world's
    faces share no vertex, so keyed per face nothing is copied: every corner keeps its family vertex, as R5b's default
    writes it. A vertex two faces share -- the copy -- is ``test_summon_view_look``'s CI item 8."""
    class ByFace(P.Look):
        def corner_key(self, fam, face_i, corner):
            return (face_i,)

    _w, cap = _mixed_world()
    pl, (t,), _keys, gltf, blob = _document(cap, look=ByFace())
    doc = Doc(gltf, blob)
    pos = doc.dec(doc.prims(doc.node(t.name))[0]["attributes"]["POSITION"])
    fam = pl.families[t.family]
    assert len({v for cs in fam.corners for v in cs}) == fam.n_vert == sum(len(cs) for cs in fam.corners)
    assert len(pos) == fam.n_vert
    idx = sorted({v[0] for p in doc.prims(doc.node(t.name)) for v in doc.dec(p["indices"])})
    assert idx == list(range(fam.n_vert))                   # every corner its own family vertex, in place
    _pl, (t2,), _k2, g2, b2 = _document(cap)
    doc2 = Doc(g2, b2)
    assert len(doc2.dec(doc2.prims(doc2.node(t2.name))[0]["attributes"]["POSITION"])) == fam.n_vert


def _twin_world():
    """THE TWIN LAW's shape (Ark's 16 GEOMs): a culled ring of 4 quads and 2 triangles, every face also listed TURNED
    ROUND on its own vertices (a quad ``(c0, c2, c1, c3)``, a triangle ``(a, c, b)``: a two-sided surface of single-sided
    faces), and the last triangle listed a third time, the same way; drawn by a linked slot on row 1."""
    quads = PS.ring(4, kind="FT4", r0=300, r1=700)
    tris = PS.ring(2, kind="FT3", r0=900, r1=1300)
    n = len(quads[0])
    verts = quads[0] + tris[0]
    faces = quads[1] + [(k, tuple(i + n for i in v), nc) for k, v, nc in tris[1]]
    twins = [(k, (v[0], v[2], v[1], v[3]) if len(v) == 4 else (v[0], v[2], v[1]), nc) for k, v, nc in faces]
    w = TI.World([(verts, faces + twins + [faces[-1]])])
    return w, w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                          {"packets": w.packets(0, row=1)}]})


def test_a_two_sided_pair_of_single_sided_faces_keeps_both_on_copies_of_their_vertices():
    """THE TWIN LAW: a triangle whose vertices an earlier triangle of its primitive already uses -- a face's twin turned
    round, or a face repeated -- is written on COPIES of them (the n-th repeat on the n-th copies), so no two written
    triangles of a primitive share a vertex set: Blender's importer calls ``Mesh.validate``, which deletes such a
    polygon (measured on Ark in Blender 5.1: 487 node triangles, each a twin, before the law). Every triangle is still
    THE WINDING RULE's triangle of its face at its family positions; a twin quad's two triangles stay joined."""
    _w, cap = _twin_world()
    pl, (t,), _keys, gltf, blob = _document(cap)
    doc = Doc(gltf, blob)
    (prim,) = doc.prims(doc.node(t.name))                      # every face culled: one primitive
    fam = pl.families[t.family]
    base = [F.view_point(v) for v in pl.bases[t.family]]
    pos = doc.dec(prim["attributes"]["POSITION"])
    flat = [v[0] for v in doc.dec(prim["indices"])]
    tris = [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]
    assert len({frozenset(x) for x in tris}) == len(tris) == 2 * 8 + 5      # 8 quads, 5 triangles: no shared set
    # 4 twin quads (4 corners each) and 2 twin triangles on their first copies, the repeat on its second
    assert len(pos) == fam.n_vert + 4 * 4 + 2 * 3 + 3
    assert all(any(_close([p], [b], 1e-6) for b in base) for p in pos)          # a copy sits on a family vertex
    want = [(fi, tri) for fi, cs in enumerate(fam.corners) for tri in P.winding(cs)]
    assert len(want) == len(tris)
    seen, level = Counter(), []
    for _fi, w in want:                                          # the n-th use of a family vertex set
        level.append(seen[frozenset(w)])
        seen[frozenset(w)] += 1
    assert sorted(Counter(level).items()) == [(0, 10), (1, 10), (2, 1)]
    by_face = {}
    for got, (fi, w), lv in zip(tris, want, level):
        assert _close([pos[i] for i in got], [base[c] for c in w], 1e-6), (got, w)   # the face's own triangle
        if lv == 0:
            assert got == w                                      # the first use keeps the family's own vertices
        else:
            assert min(got) >= fam.n_vert                        # a repeat: copies only
        by_face.setdefault(fi, []).append(got)
    joined = [fs for fs in by_face.values() if len(fs) == 2 and min(fs[0]) >= fam.n_vert]
    assert len(joined) == 4 and all(len(set(a) & set(b)) == 2 for a, b in joined)   # each twin quad: one edge


def _tris(doc, prim):
    flat = [v[0] for v in doc.dec(prim["indices"])]
    return [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]


def _written_vertex_of(tris, fam):
    """Each written vertex -> the family vertex it stands for, read by pairing each written triangle (one primitive:
    the faces in order) with THE WINDING RULE's triangle of its face -- copies included."""
    want = [w for cs in fam.corners for w in P.winding(cs)]
    assert len(want) == len(tris)
    out = {}
    for got, w in zip(tris, want):
        for gi, fv in zip(got, w):
            assert out.setdefault(gi, fv) == fv
    return out


def test_the_twin_laws_copies_carry_the_morph_targets_of_the_vertices_they_copy():
    """THE TWIN LAW's copies are their family vertices in all but the index. On a family with MORPH TARGETS -- a
    plain GEOM whose drawn pool moves (the slot names a record whose pool is not the container's) -- each copy's
    target delta is its vertex's, so a drawn snapshot moves a twin face with its pair. An EXPLODED family never
    copies: each face has corners of its own, so no two of its triangles share a vertex set."""
    w, _cap = _twin_world()
    base = w.bases[0]
    exploded = P._family(w.blob, EC.parse_geom(w.blob, base), True, ())
    sets = [frozenset(tri) for cs in exploded.corners for tri in P.winding(cs)]
    assert len(set(sets)) == len(sets)
    pool = PS.container_positions(w.blob, base)
    moved = [(x + 150, round(y * 1.25), z - 40) for x, y, z in pool]
    recs = [w.records[0], PS.record(w.blob, base, enc=PS.enc_of(w.blob, base), positions=moved)]
    cams = PS.cams(4)
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, rec)]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], pos, w.faces(0))}]
           for row, (rec, pos) in {1: (0, pool), 2: (1, moved)}.items()}
    pl, (t,), keys, gltf, blob = _document(PS.arena_cast(w.blob, recs, lay))
    assert [(d.row, d.record) for d in pl.draws] == [(1, 0), (2, 1)]
    fam = pl.families[t.family]
    assert not fam.exploded
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    (prim,) = doc.prims(node)
    of = _written_vertex_of(_tris(doc, prim), fam)
    assert sum(1 for wi in of if wi >= fam.n_vert) == 4 * 4 + 2 * 3 + 3        # the copies THE TWIN LAW wrote
    (target,) = prim["targets"]
    pos, delta = doc.dec(prim["attributes"]["POSITION"]), doc.dec(target["POSITION"])
    for wi, fv in of.items():                                   # base + delta = the drawn pool, copies too
        assert _close([[pos[wi][i] + delta[wi][i] for i in range(3)]], [F.view_point(moved[fv])], 1e-5), (wi, fv)
    assert [doc.value(node, "weights", k.frame) for k in keys] == [[0.0], [0.0], [1.0], [1.0]]


def test_the_twin_laws_copies_carry_the_joint_of_the_vertices_they_copy():
    """On a MULTI-BONE family each copy is skinned to its vertex's bone (JOINTS_0), so a twin face follows its pair's
    bone and lands where the plugin drew it."""
    verts = [p for b in range(2) for p in TI._quad(0, 0, 100) + TI._quad(150, -60, 100)]
    faces = [("FT4", tuple(range(4 * f, 4 * f + 4)), True) for f in range(4)]
    twins = [(k, (v[0], v[2], v[1], v[3]), nc) for k, v, nc in faces]
    w = TI.World([(verts, faces + twins, [8, 8])], bones={0: 2})
    block = [(_r9(2560), (-400, 0, 0)), (IDENT, (500, 120, 0))]
    bones = [0] * 8 + [1] * 8
    cap = w.cast({2: [{"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(4, 0)]},
                      {"packets": w.packets(0, row=2, block=block, bones=bones)}]})
    pl, (t,), keys, gltf, blob = _document(cap)
    fam = pl.families[t.family]
    assert fam.bones == 2 and [len(d.block) for d in pl.draws] == [2]
    doc = Doc(gltf, blob)
    node = doc.node(t.name)
    (prim,) = doc.prims(node)
    of = _written_vertex_of(_tris(doc, prim), fam)
    copies = [wi for wi in of if wi >= fam.n_vert]
    assert len(copies) == 4 * 4 and {fam.bone_of[of[wi]] for wi in copies} == {0, 1}
    jts = [j[0] for j in doc.dec(prim["attributes"]["JOINTS_0"])]
    assert all(jts[wi] == fam.bone_of[fv] for wi, fv in of.items())
    skin = gltf["skins"][gltf["nodes"][node]["skin"]]
    pos = doc.dec(prim["attributes"]["POSITION"])
    f = keys[2].frame
    for wi, fv in of.items():
        r9, tb = block[fam.bone_of[fv]]
        nat = [sum(r9[3 * a + c] / ONE * verts[fv][c] for c in range(3)) + tb[a] for a in range(3)]
        assert _apply(doc.world(skin["joints"][jts[wi]], f), pos[wi]) == pytest.approx(F.view_point(nat), abs=1e-5)


def test_a_decomposition_off_a_rotation_and_axis_scale_is_measured():
    """``pose`` reports how far ``Q diag(S)`` is from a sheared matrix, relative to its largest column."""
    assert P.pose(IDENT + (0, 0, 0))[3] == 0.0 and P.pose((0,) * 12)[3] == 0.0
    assert P.pose(TI._rot(0.2, shear=0.3) + (0, 0, 0))[3] > 0.05


# ================================================================ THE DECOMPOSITION LAW (S6: the polar rotation)
def _matmul3(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _rotation(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = (math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll),
                              math.sin(roll))
    rz = [[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]]
    ry = [[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]]
    rx = [[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]]
    return _matmul3(_matmul3(rz, ry), rx)


def _rebuilt(q, s):
    return [[q[i][j] * s[j] for j in range(3)] for i in range(3)]


def _worst(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(3) for j in range(3))


@pytest.mark.parametrize("scale", [(0.6, 0.6, 0.6), (0.3, 1.7, 0.9), (-0.6, 0.6, 0.6), (0.6, -0.4, 0.8),
                                   (0.5, 0.7, -1.1), (0.0, 0.8, 0.8), (0.9, 0.0, 0.4), (0.0, -0.5, 0.7)])
def test_the_polar_decomposition_is_exact_for_a_rotation_times_an_axis_scale(scale):
    """``polar_decompose`` gives back a rotation and a per-axis scale exactly -- a MIRROR as one negative scale on
    the column mirrored, a FLATTENED axis as a zero scale -- and ``Q`` is always a proper rotation."""
    q0 = _rotation(0.7, -0.4, 1.9)
    m = _rebuilt(q0, scale)
    q, s = P.polar_decompose(m)
    assert _worst(_rebuilt(q, s), m) < 1e-12
    assert abs(P._det3(q) - 1.0) < 1e-12 and _worst(_matmul3([list(r) for r in zip(*q)], q),
                                                    [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]) < 1e-12
    if min(scale) < 0 and 0.0 not in scale:
        assert sum(1 for x in s if x < 0) == 1             # any column can carry it: a mirror and a half turn


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_a_mirror_keeps_the_rotation_nearest_the_identity(axis):
    """Negating any one column of an improper polar factor gives a rotation with the same ``Q diag(s)``: the kit
    keeps the one nearest the identity, so a matrix mirrored on one axis is no rotation and that axis's scale
    negative -- not a half turn and another axis negative."""
    m = [[(-0.75 if i == axis else 0.75) if i == j else 0.0 for j in range(3)] for i in range(3)]
    q, s = P.polar_decompose(m)
    assert _worst(q, [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]) < 1e-12
    assert s == pytest.approx([-0.75 if j == axis else 0.75 for j in range(3)])


def test_the_polar_rotation_spreads_a_shear_that_gram_schmidt_leaves_on_one_column():
    """Integer words are never quite orthogonal. On a sheared matrix the POLAR rotation is the one whose ``Q^T M``
    is symmetric (the rotation nearest M, each column weighted by its size), and its worst entry error is about
    half Gram-Schmidt's (``creature.axis_decompose``, largest column first: the whole shear on the smaller
    column) -- what lets a TRS re-quantise to within a word of the plugin's (G5c-v, G5e-c, measured at S6)."""
    from ff9mapkit.summons.view import creature as CR
    for shear in (0.002, 0.01, 0.03):
        words = TI._rot(0.5, shear=shear)
        m = [[words[3 * i + j] / ONE for j in range(3)] for i in range(3)]
        q, s = P.polar_decompose(m)
        qtm = _matmul3([list(r) for r in zip(*q)], m)
        assert _worst(qtm, [list(r) for r in zip(*qtm)]) < 1e-9          # Q^T M symmetric: the polar factor
        qa, sa = CR.axis_decompose(m)
        e_polar, e_axis = _worst(_rebuilt(q, s), m), _worst(_rebuilt(qa, sa), m)
        assert e_polar < 0.6 * e_axis
        assert P.pose(words + (0, 0, 0))[3] == pytest.approx(e_polar / max(
            math.sqrt(sum(m[i][j] ** 2 for i in range(3))) for j in range(3)))


# ================================================================ THE MIRROR LAW (S6)
def test_a_mirrored_draw_wears_its_own_node_and_a_mesh_wound_the_other_way():
    """A slot draws a CULLED ring plain, MIRRORED, then plain again: the plugin draws only its front-class faces
    (y-down cross > 0) each time. The mirrored draw goes on a node of its own (``ff9_mirrored``) whose mesh is the
    family's wound the other way, so under glTF's determinant rule (a node whose world determinant is negative
    shows its CLOCKWISE triangles) every face the plugin drew is front on the written node, and every face it
    culled is back -- on the plain node's winding, all of them would be the other way round."""
    verts, ring_faces = PS.ring(8)
    faces = [(k, (v[1], v[0], v[3], v[2]), nc) if i % 2 else (k, v, nc) for i, (k, v, nc) in enumerate(ring_faces)]
    w = TI.World([(verts, faces)])                                      # every other face wound the other way
    cams = PS.cams(4)
    mir = (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096)                          # x mirrored
    poses = {1: (IDENT, (0, 0, 0)), 2: (mir, (30, -20, 10)), 3: (IDENT, (60, 0, 0))}
    lay = {}
    drawn = {}
    for row, (r9, t) in poses.items():
        scr = P.project(cams[row], ((*r9, *t),), [0] * len(verts), verts)
        drawn[row] = [i for i, (_k, v, _nc) in enumerate(faces) if P._cross([scr[c] for c in v]) > 0]
        assert 0 < len(drawn[row]) < len(faces)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": M(t, r9), "slots": [(4, 0)]},
                    {"packets": w.packets(0, t, row=row, r9=r9, only=drawn[row])}]
    pl, trs, keys, gltf, blob = _document(w.cast(lay))
    assert [(t.mirrored, [d.row for d in t.draws if d is not None]) for t in trs] == [(False, [1, 3]), (True, [2])]
    doc = Doc(gltf, blob)
    plain_node, mir_node = (doc.node(t.name) for t in trs)
    assert gltf["nodes"][mir_node]["extras"]["ff9_mirrored"] is True
    assert gltf["nodes"][plain_node]["extras"]["ff9_mirrored"] is False
    plain_mesh = gltf["meshes"][gltf["nodes"][plain_node]["mesh"]]
    mir_mesh = gltf["meshes"][gltf["nodes"][mir_node]["mesh"]]
    assert "_mirrored" in mir_mesh["name"] and "_mirrored" not in plain_mesh["name"]
    tri = {n: [tuple(x[0] for x in doc.dec(p["indices"]))] for n, p in
           (("plain", plain_mesh["primitives"][0]), ("mir", mir_mesh["primitives"][0]))}
    pi = [tri["plain"][0][k:k + 3] for k in range(0, len(tri["plain"][0]), 3)]
    mi = [tri["mir"][0][k:k + 3] for k in range(0, len(tri["mir"][0]), 3)]
    assert mi == [(a, c, b) for a, b, c in pi]                          # the plain mesh, each triangle reversed

    def viewer_front(node, triangles, frame):
        """glTF's rule: counter-clockwise toward the eye, clockwise where the world determinant is negative."""
        m = doc.world(node, frame)
        pos = doc.dec(gltf["meshes"][gltf["nodes"][node]["mesh"]]["primitives"][0]["attributes"]["POSITION"])
        world = [_apply(m, p) for p in pos]
        eye = doc.value(doc.node(GLB.CAMERA_NODE), "translation", frame)
        det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
               + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
        out = []
        for a, b, c in triangles:
            u = [world[b][i] - world[a][i] for i in range(3)]
            v = [world[c][i] - world[a][i] for i in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            ccw = sum(n[i] * (eye[i] - world[a][i]) for i in range(3)) > 0
            out.append(ccw != (det < 0))
        return out
    for node, tris_, row in ((plain_node, pi, 1), (mir_node, mi, 2), (plain_node, pi, 3)):
        front = viewer_front(node, tris_, keys[row].frame)
        want = [k in drawn[row] for k in range(len(faces)) for _ in (0, 1)]   # two triangles per quad, in order
        assert front == want, row
    # CONTROL: the plain winding on the mirrored node turns every face round
    assert viewer_front(mir_node, pi, keys[2].frame) == [k not in drawn[2] for k in range(len(faces)) for _ in (0, 1)]
    block = P.manifest_block(pl, trs, gltf)
    assert any(s.startswith("1 draw(s) are MIRRORED") and "a node of its own" in s for s in block["disclosures"])


def test_winding_refuses_a_face_of_another_corner_count():
    assert P.winding((1, 2, 3)) == [(1, 3, 2)] and P.winding((0, 1, 2, 3)) == [(0, 2, 1), (1, 2, 3)]
    with pytest.raises(ValueError):
        P.winding((1, 2))


# ================================================================ CI 10: the sidecar's props block
def _block():
    _w, cap = _poses_world()
    pl, trs, _keys, gltf, _blob = _document(cap)
    return P.manifest_block(pl, trs, gltf)


def test_the_props_block_validates_round_trips_and_discloses_what_the_cast_holds():
    block = _block()
    doc = MAN.make(effect=999, glb="x_cast.glb", frame_start=1, frame_end=4, camera_node=GLB.CAMERA_NODE, props=block)
    assert MAN.loads(MAN.dumps(doc))["props"] == json.loads(json.dumps(block))
    assert block["disclosures"][0].startswith("the props are untextured")
    assert any("MIRRORED" in s for s in block["disclosures"]) and any("flattened" in s for s in block["disclosures"])
    assert block["view_word"] == {"values": 1} and block["draws"]["off_keys"] == 0


#: a FLATTENED matrix whose dead axis is a COLUMN and no ROW: a turn about x (3-4-5) times diag(0.625, 0.625, 0)
_FLAT_COLUMN = (2560, 0, 0, 0, 1536, 0, 0, 2048, 0)


def test_the_mirrored_and_flattened_counts_read_the_determinant_and_a_dead_column():
    """THE MIRROR LAW's count is the draws whose determinant is NEGATIVE -- a flattened draw (determinant 0) is not
    mirrored -- and a FLATTENED draw is one whose matrix has a dead COLUMN (an axis scaled to 0: ef227's rings).
    Here the flattened draw is turned so no ROW of its matrix is dead; a dead row alone is no flattened axis."""
    assert P._flat(_FLAT_COLUMN + (0, 0, 0)) and not any(not any(_FLAT_COLUMN[3 * i:3 * i + 3]) for i in range(3))
    dead_row = (4096, 0, 2048, 0, 4096, 2048, 0, 0, 0)
    assert not P._flat(dead_row + (0, 0, 0)) and P._det(dead_row) == 0
    _w, cap = _poses_world(flat=_FLAT_COLUMN)
    pl, trs, _keys, gltf, _blob = _document(cap)
    assert [(t.mirrored, [d.row for d in t.draws if d is not None]) for t in trs] == [(False, [1, 3]), (True, [2])]
    say = P.manifest_block(pl, trs, gltf)["disclosures"]
    assert [s.split(" draw(s) are ")[0] for s in say if " draw(s) are MIRRORED" in s] == ["1"]
    assert [s.split(" draw(s) are ")[0] for s in say if " draw(s) are flattened" in s] == ["1"]


def test_a_draw_off_a_rotation_and_axis_scale_is_recorded_on_its_node_and_disclosed():
    """A draw whose matrix is no rotation times an axis scale (a shear) is written as the nearest one: its node
    records the decomposition's error (``ff9_decomp_max``, the worst of its draws) and the sidecar discloses every
    node past ``ROUGH_LIMIT``. CONTROL: exactly orthogonal words record 0 and disclose nothing."""
    sheared = TI._rot(0.2, shear=0.3)
    w = TI.World([TI.ring()])
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": M(t, r9), "slots": [(4, 0)]},
                 {"packets": w.packets(0, t, row=row, r9=r9)}]
           for row, (r9, t) in {1: (IDENT, (0, 0, 0)), 2: (sheared, (40, 0, 0))}.items()}
    pl, trs, _keys, gltf, _blob = _document(w.cast(lay))
    (t,) = trs
    assert [d.row for d in t.draws if d is not None] == [1, 2]
    err = round(P.pose(sheared + (40, 0, 0))[3], 6)
    assert err > CR.ROUGH_LIMIT
    node = next(n for n in gltf["nodes"] if n.get("name") == t.name + G.VIEW_NAME_MARK)
    assert node["extras"]["ff9_decomp_max"] == err
    assert ("1 node(s) hold a draw whose matrix is not a rotation and axis scale (off by up to %.3f of its size): "
            "written as the nearest" % err) in P.manifest_block(pl, trs, gltf)["disclosures"]
    _w, exact = _poses_world()
    pl, trs, _keys, gltf, _blob = _document(exact)
    assert [n["extras"]["ff9_decomp_max"] for n in gltf["nodes"] if "ff9_decomp_max" in (n.get("extras") or {})] == [
        0.0, 0.0]
    assert not any("not a rotation" in s for s in P.manifest_block(pl, trs, gltf)["disclosures"])


def _broken(path, value):
    b = json.loads(json.dumps(_block()))
    holder = b
    for k in path[:-1]:
        holder = holder[k] if not isinstance(holder, dict) or k in holder else holder[next(iter(holder))]
    if value is _DEL:
        del holder[path[-1]]
    else:
        holder[path[-1]] = value
    return b


_DEL = object()
_NODE = "<node>"


@pytest.mark.parametrize("path, value", [
    (("version",), 2), (("version",), True), (("nodes",), []), (("nodes", _NODE, "geom"), "8fc20"),
    (("nodes", _NODE, "geom"), "0xzz"), (("nodes", _NODE, "twins"), [7]), (("nodes", _NODE, "bones"), 0),
    (("nodes", _NODE, "exploded"), 0), (("nodes", _NODE, "targets"), -1), (("nodes", _NODE, "slots"), ["4"]),
    (("nodes", _NODE, "draws"), _DEL), (("draws", "identified"), -3), (("draws", "stacked"), _DEL),
    (("draws", "by_tier"), {"T1": "3"}), (("draws", "written"), 1.5), (("unidentified", "by_geom"), [1]),
    (("claims", "pre"), _DEL), (("view_word",), {"values": True}), (("disclosures",), [1]),
    (("disclosures",), "x"), (("claims",), None)])
def test_a_malformed_props_block_is_refused(path, value):
    b = _broken(path, value)
    with pytest.raises(ValueError, match="props"):
        MAN.make(effect=999, glb="x_cast.glb", frame_start=1, frame_end=4, camera_node="c", props=b)


def test_a_props_block_that_is_not_an_object_is_refused():
    for bad in ([], "props", 3):
        with pytest.raises(ValueError, match="props"):
            MAN.make(effect=1, glb="x.glb", frame_start=1, frame_end=2, camera_node="c", props=bad)
