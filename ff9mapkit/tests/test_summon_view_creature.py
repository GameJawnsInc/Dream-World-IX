"""The cast's creature (``ff9mapkit.summons.view.creature``, viewing plan R3) on synthetic captures: the drawn
gate, the rotation x axis-scale fit, the bake read back from the WRITTEN document the way a viewer evaluates
it (every joint down the written hierarchy, skinned through its inverse bind matrix) against the plugin's
own bone x vertex, the mirrored / collapsed / undrawn ticks, the hide mask, and the export. No DLL, no
game byte: the creature is hand-built, the container is the kit's synthetic fixture."""
from __future__ import annotations

import json
import math

import pytest

from ff9mapkit.models import _gltf_io
from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.summons.view import cast as CAST
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import manifest as MAN
from tests import _sfxcast_synth as SY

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


# ------------------------------------------------------------------ small matrix helpers
def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def rot(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    return m


def diag(*d):
    return [[d[0], 0, 0], [0, d[1], 0], [0, 0, d[2]]]


def scl(m, k):
    return [[k * x for x in r] for r in m]


def apply(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def view(p):
    return [p[0] * S, -p[1] * S, -p[2] * S]


# ------------------------------------------------------------------ a 3-bone creature (no game byte)
LENS = (0.0, 500.0, 400.0)
LOCAL = {0: [], 1: [(60, 0, 100), (-60, 30, 200), (0, -80, 350)], 2: [(40, 40, 50), (-40, 10, 300), (5, -70, 200)]}


def model(on_root=False):
    bones = [{"name": "bone%03d" % k, "parent": None if k == 0 else "bone%03d" % (k - 1),
              "pos": [0.0, 0.0, LENS[k]], "rot": [0.0, 0.0, 0.0, 1.0], "scale": [1.0, 1.0, 1.0]} for k in range(3)]
    rest = [sum(LENS[:k + 1]) for k in range(3)]
    local = {**LOCAL, **({0: [(30, 30, -20), (-30, 20, 10), (0, -40, 0)]} if on_root else {})}
    meshes, owner = [], []
    for m, bs in enumerate(((0, 1), (2,))):
        verts, weights = [], []
        for b in bs:
            for x, y, z in local[b]:
                verts.append([float(x), float(y), z + rest[b]])
                weights.append([(b, 1.0)])
                owner.append((m, b, (x, y, z)))
        n = len(verts)
        meshes.append({"name": "mesh%d" % m, "verts": verts, "normals": None, "uvs": [[0.0, 0.0]] * n,
                       "submeshes": [{"material_idx": 0, "tris": [[i, i + 1, i + 2] for i in range(0, n - 2, 3)]}],
                       "weights": weights})
    mdl = {"geo": "SYN", "geo_id": 0, "type_int": None, "root_bone": "bone000", "bones": bones, "meshes": meshes,
           "materials": [{"name": "syn", "texture": None}], "textures": {}}
    return mdl, owner


def chain(sigma=0.5, yaw=0.3, t=(100, -2000, 9000), s1=(1.0, 0.7, 1.3), bend=0.6, mirror=False):
    """The plugin's composition down the chain: W0 = anchor . Rx(0.2); W1 = W0 . Rz(bend) diag(s1);
    W2 = W1 . Rx(-bend) -- bone 1's non-uniform scale shears bone 2's WORLD (a flat skeleton cannot hold it).
    -> (anchor (R, t), [(R_k, t_k)])"""
    a = scl(rot(1, yaw), sigma)
    if mirror:
        a = mul(a, diag(1, 1, -1))
    w0 = mul(a, rot(0, 0.2))
    w1 = mul(w0, mul(rot(2, bend), diag(*s1)))
    w2 = mul(w1, rot(0, -bend))
    t0 = list(t)
    t1 = [t0[i] + apply(w0, (0, 0, LENS[1]))[i] for i in range(3)]
    t2 = [t1[i] + apply(w1, (0, 0, LENS[2]))[i] for i in range(3)]
    return (a, t0), [(w0, t0), (w1, t1), (w2, t2)]


def tick(anchor, worlds, **kw):
    return dict({"anchor": SY.words(*anchor), "bones": [SY.words(r, t) for r, t in worlds]}, **kw)


def capture_of(ticks, n=12, bone_count=3):
    rows = SY.orbit_rows(n)
    SY.creature(rows, ticks)
    return CAP.build(SY.result(rows), container_sha256="ab" * 32, container_source="synthetic",
                     kit_version="test", bone_count=bone_count)


def keys_of(cap):
    return [k.frame for k in CAM.camera_track(cap.camera)[0]]


# ------------------------------------------------------------------ evaluating the WRITTEN document
def _trs(t, r, s):
    x, y, z, w = r
    m = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[m[i][0] * s[0], m[i][1] * s[1], m[i][2] * s[2], t[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]


class Doc:
    """A written cast document evaluated the way a viewer does."""

    def __init__(self, gltf, blob):
        self.g, self.b = gltf, blob
        an = gltf["animations"][0]
        self.anim = {}
        for c in an["channels"]:
            t = c["target"]
            if "node" in t:
                self.anim[(t["node"], t["path"])] = _gltf_io.decode_accessor(gltf, blob, an["samplers"][c["sampler"]]["output"])
        self.parent = {c: i for i, n in enumerate(gltf["nodes"]) for c in n.get("children", [])}
        skin = gltf["skins"][0]
        flat = _gltf_io.decode_accessor(gltf, blob, skin["inverseBindMatrices"])
        self.ibm = [[[m[c * 4 + r] for c in range(4)] for r in range(4)] for m in flat]
        self.joints = skin["joints"]
        self.flight = next(i for i, n in enumerate(gltf["nodes"]) if n.get("name") == CR.FLIGHT_NODE)

    def world(self, node, i):
        n = self.g["nodes"][node]
        get = lambda p, d: self.anim[(node, p)][i] if (node, p) in self.anim else n.get(p, d)  # noqa: E731
        m = _trs(get("translation", [0, 0, 0]), get("rotation", [0, 0, 0, 1]), get("scale", [1, 1, 1]))
        return mul(self.world(self.parent[node], i), m) if node in self.parent else m

    def skin(self, i, mesh_i):
        """Every vertex of written mesh ``mesh_i`` skinned on key ``i``."""
        mesh = self.g["meshes"][self.g["nodes"][[k for k, n in enumerate(self.g["nodes"]) if "mesh" in n][mesh_i]]["mesh"]]
        attrs = mesh["primitives"][0]["attributes"]
        pos = _gltf_io.decode_accessor(self.g, self.b, attrs["POSITION"])
        jts = _gltf_io.decode_accessor(self.g, self.b, attrs["JOINTS_0"])
        mats = [mul(self.world(j, i), self.ibm[k]) for k, j in enumerate(self.joints)]
        return [[sum(mats[j[0]][r][c] * (list(p) + [1.0])[c] for c in range(4)) for r in range(3)]
                for p, j in zip(pos, jts)]


def written(cap, mdl, layout="auto"):
    keys = CAM.camera_track(cap.camera)[0]
    track = CR.bake(cap, [k.frame for k in keys], mdl, layout=layout)
    gltf, blob = GLB.cast_document(keys, effect=999, creature=CR.attach(mdl, track))
    return track, Doc(gltf, blob), gltf


def worst_error(cap, track, doc, owner):
    """Max distance of the written skin from the plugin's bone x vertex over every drawn key, relative to
    the creature's rest span (view frame)."""
    span = 900.0 * S
    row_of = {f: i for i, f in F.strict_frames([r["frame"] for r in cap.camera])}
    worst, keys = 0.0, 0
    for i, f in enumerate(track.frames):
        if not track.shown[i]:
            continue
        keys += 1
        blk = cap.bones_of(row_of[f])
        got = doc.skin(i, 0) + doc.skin(i, 1)
        for (m, b, v), p in zip(owner, got):
            r9, t3 = blk[b]
            nat = view([sum(r9[3 * a + c] / 4096.0 * v[c] for c in range(3)) + t3[a] for a in range(3)])
            worst = max(worst, math.dist(nat, p) / span)
    return worst, keys


# ================================================================ the drawn gate and the fit
def test_drawn_needs_a_new_block_in_this_ticks_arena():
    assert CR.drawn({"in_arena": True, "moved": True, "bones_row": 0})
    stale = {"in_arena": True, "moved": False, "bones_row": 0, "counter": 7}
    assert not CR.drawn(stale) and not CR.drawn(stale, {"counter": 7})        # two ticks old, not redrawn
    # drawn again at the SAME address after one skipped tick (Ark f786, counter 24 -> 1): the counter says new
    assert CR.drawn(stale, {"counter": 6})
    # ...but a motion restarting WITHOUT a draw leaves it at 0 over a garbage block (Madeen f373, 13 -> 0)
    assert not CR.drawn(dict(stale, counter=0), {"counter": 13})
    assert not CR.drawn({"in_arena": False, "moved": True, "bones_row": 0})     # another tick's half
    assert not CR.drawn({"in_arena": True, "moved": True, "bones_row": -1})     # nothing read
    assert not CR.drawn(None) and not CR.drawn({"in_arena": None, "moved": True, "bones_row": 0})


@pytest.mark.parametrize("m", [
    mul(rot(1, 0.7), diag(2.0, 0.5, 1.2)),                       # rotation x non-uniform scale
    mul(rot(2, -1.1), diag(1.0, 1.0, -3.0)),                     # mirrored: one negative axis
    mul(rot(0, 0.4), diag(0.8, 0.0, 1.5)),                       # flattened to a plane
])
def test_axis_decompose_is_exact_for_a_rotation_times_an_axis_scale(m):
    q, s = CR.axis_decompose(m)
    assert CR._det(q) == pytest.approx(1.0)
    assert all(math.isclose(q[i][j] * s[j], m[i][j], abs_tol=1e-12) for i in range(3) for j in range(3))


def test_a_collapsed_matrix_has_no_similarity():
    assert CR.similarity(diag(0, 0, 0)) is None
    sigma, q = CR.similarity(scl(rot(1, 0.5), -0.75))
    assert sigma == pytest.approx(-0.75) and CR._det(q) == pytest.approx(1.0)


# ================================================================ the bake, read back
def test_the_written_creature_is_where_the_plugin_drew_it():
    mdl, owner = model()
    ticks = {i: tick(*chain(yaw=0.1 * i, bend=0.3 + 0.05 * i, t=(10 * i, -2000, 9000 - 50 * i))) for i in (2, 3, 4, 6, 7)}
    cap = capture_of(ticks)
    track, doc, _g = written(cap, mdl)
    err, keys = worst_error(cap, track, doc, owner)
    assert keys == 5 and err < 1e-3, err
    # bone 1's non-uniform scale shears bone 2's world: only the chain holds it, so it is kept
    assert track.parents == [None, 0, 1]
    flat_track, flat_doc, _g = written(cap, mdl, layout="flat")
    assert worst_error(cap, flat_track, flat_doc, owner)[0] > 20 * err    # the control fails


def test_a_junk_root_does_not_poison_the_bones_below_it():
    mdl, owner = model()                                         # no vertex on bone 0 (Madeen's root)
    ticks = {i: tick(*chain(yaw=0.1 * i)) for i in (2, 3, 4, 5)}
    # bone 0's words on one tick: Madeen's measured junk (column norms near 8, a root 4e6 units away)
    ticks[3]["bones"][0] = ([30000, 5, 3343, 0, -4091, 2, 16924, 195, 2354], [-22400, -6317, -3980812])
    cap = capture_of(ticks)
    track, doc, _g = written(cap, mdl)
    err, _k = worst_error(cap, track, doc, owner)
    assert err < 1e-3 and track.parents == [None, None, 1]      # bone 1 hangs from the flight
    assert any("hang from the flight" in n for n in track.notes)
    assert any("not a rotation and scale" in n for n in track.notes)
    chain_track, chain_doc, _g = written(cap, mdl, layout="chain")
    assert worst_error(cap, chain_track, chain_doc, owner)[0] > 0.05   # the control: the junk poisons bone 1


@pytest.mark.parametrize("s1", [(1.0, 0.0, 1.3), (0.0, 1.0, 1.3), (1.0, 0.8, 0.0)])
def test_a_parent_squashed_flat_on_one_tick_keeps_the_chain_and_the_creature(s1):
    """A bone scaled to zero on one axis (an unfold, or a part hidden by scale) makes its children's parent
    singular there. The chain stays (one tick must not move the branch onto the flight for the whole
    cast), the creature stays shown, and the children are solved in the parent's remaining axes -- exactly,
    whether the flat axis is the child's own rotation axis (x: a one-parameter family) or not."""
    mdl, owner = model()
    ticks = {i: tick(*chain(yaw=0.1 * i, bend=0.3 + 0.05 * i)) for i in (2, 3, 4, 6, 7)}
    ticks[5] = tick(*chain(yaw=0.5, s1=s1))                             # bone 1 flat on one axis
    cap = capture_of(ticks)
    track, doc, _g = written(cap, mdl)
    assert track.parents == [None, 0, 1] and all(track.shown[track.frames.index(cap.camera[r]["frame"])]
                                                  for r in ticks)
    # the flat tick included: there the child's integer-rounded offset (up to ~1 unit off the parent's
    # plane) is the one thing a plane cannot carry -- the rounding floor, 0.1% of this 900-unit creature
    assert worst_error(cap, track, doc, owner)[0] < 2e-3
    assert not any("collapsed" in n or "not shown" in n for n in track.notes)


def test_a_parent_flat_on_every_tick_stays_exact_as_the_child_turns():
    """The completion must not drift or cycle when every tick is flat and the pose moves slowly (the
    verification round's undamped solver fell into a 2-cycle here: 9% of the creature's size)."""
    mdl, owner = model()
    ticks = {i: tick(*chain(yaw=0.01 * i, bend=0.3 + 0.002 * i, s1=(1.0, 0.8, 0.0))) for i in range(2, 60)}
    cap = capture_of(ticks, n=62)
    track, doc, _g = written(cap, mdl)
    assert track.parents == [None, 0, 1] and sum(track.shown) == 58
    assert worst_error(cap, track, doc, owner)[0] < 2e-3


@pytest.mark.parametrize("s1", [(0.0, 0.0, 1.3), (0.0, 0.0, 0.0), (1.0, 0.003, 1.3), (0.001, 0.001, 1.3)])
def test_a_parent_squashed_to_a_line_a_point_or_nearly_flat_keeps_the_chain(s1):
    """Below rank 2 (a part hidden by scaling it to nothing) and a few fp12 steps above zero (where a plain
    inverse amplifies rounding): the chain stays, the creature stays shown, the child stays exact."""
    mdl, owner = model()
    ticks = {i: tick(*chain(yaw=0.1 * i, bend=0.3 + 0.05 * i)) for i in (2, 3, 4, 6, 7)}
    ticks[5] = tick(*chain(yaw=0.5, s1=s1))
    cap = capture_of(ticks)
    track, doc, _g = written(cap, mdl)
    assert track.parents == [None, 0, 1] and sum(track.shown) == 6
    assert worst_error(cap, track, doc, owner)[0] < 2e-3
    assert not any("not shown" in n or "hang from the flight" in n for n in track.notes)


def test_the_completion_finds_the_exact_local_from_any_previous_pose():
    """Random flat parents, random child locals (mirrors included), and a previous pose that is the rest
    pose -- no useful history: every fit lands at the rounding floor."""
    import random
    rng = random.Random(5)
    worst = 0.0
    for _ in range(150):
        sig = rng.uniform(0.2, 1.5)
        d = [rng.uniform(0.3, 1.6) for _ in range(3)]
        d[rng.randrange(3)] = 0.0
        parent = scl(mul(rot(2, rng.uniform(-3, 3)), mul(rot(0, rng.uniform(-3, 3)), diag(*d))), sig)
        sl = [rng.uniform(0.5, 1.5) * (-1 if rng.random() < 0.2 else 1) for _ in range(3)]
        local = mul(rot(1, rng.uniform(-3, 3)), mul(rot(0, rng.uniform(-3, 3)), diag(*sl)))
        pt = [rng.uniform(-5000, 5000) for _ in range(3)]
        wt = [pt[i] + apply(parent, (0, 0, 400))[i] for i in range(3)]
        r9p, t3p = SY.words(parent, pt)
        r9c, t3c = SY.words(mul(parent, local), wt)
        r = CR._fit((CR._m3(r9p), [float(x) for x in t3p]), (CR._m3(r9c), [float(x) for x in t3c]),
                    ([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]], [0.0, 0.0, 0.0]))
        worst = max(worst, r[4] / sig)
    assert worst < 5e-3, worst


@pytest.mark.parametrize("sigma", [3e-4, 1e-3, 0.004])
def test_a_near_collapsed_tick_does_not_move_a_sheared_chain(sigma):
    """fp12 rounding decides a creature drawn at a few words of scale: such a tick must not vote a joint
    off its chain (Bahamut f129, at 0.015, moved two bones on noise alone before the vote ignored it)."""
    mdl, owner = model()
    ticks = {i: tick(*chain(yaw=0.1 * i, s1=(1.0, 0.94, 1.0))) for i in (2, 3, 4, 6, 7, 8)}
    ticks[5] = tick(*chain(sigma=sigma, yaw=2.085, bend=0.791, s1=(1.0, 0.94, 1.0)))
    cap = capture_of(ticks)
    track, doc, _g = written(cap, mdl)
    assert track.parents == [None, 0, 1] and not any("hang from the flight" in n for n in track.notes)


def test_a_mirrored_tick_is_a_negative_flight_and_a_mirrored_creature():
    mdl, owner = model(on_root=True)
    cap = capture_of({2: tick(*chain()), 3: tick(*chain(mirror=True)), 4: tick(*chain())})
    track, doc, _g = written(cap, mdl)
    assert worst_error(cap, track, doc, owner)[0] < 1e-3
    i = track.frames.index(cap.camera[3]["frame"])
    assert track.flight_s[i][0] < 0 < track.flight_s[i - 1][0]
    w = doc.world(doc.joints[2], i)
    assert CR._det([r[:3] for r in w[:3]]) < 0                   # the written creature is mirrored there
    assert any("MIRRORED on 1 frame" in n for n in track.notes)


def test_a_collapsed_tick_shows_nothing_and_says_so():
    mdl, _owner = model()
    zero = (diag(0, 0, 0), (0, -7168, 3072))
    cap = capture_of({2: tick(*chain()), 3: tick(zero, [zero] * 3), 4: tick(*chain())})
    track, _doc, _g = written(cap, mdl)
    i = track.frames.index(cap.camera[3]["frame"])
    assert track.flight_s[i] == [0.0, 0.0, 0.0] and not track.shown[i]
    assert any("collapsed to a point on 1 frame" in n for n in track.notes)


def test_ticks_that_do_not_draw_hide_the_creature_and_hold_its_pose():
    mdl, _owner = model()
    cap = capture_of({2: tick(*chain()), 3: tick(*chain(yaw=0.4), moved=False), 5: tick(*chain(yaw=0.9)),
                      7: tick(*chain(yaw=0.2), moved=False, drew=True)})
    track, _doc, _g = written(cap, mdl)
    shown = dict(zip(track.frames, track.shown))
    # row 3: a stale block in this tick's half; row 7: drawn at row 5's address, the counter advanced
    assert [shown[cap.camera[r]["frame"]] for r in range(1, 9)] == [False, True, False, False, True, False, True,
                                                                     False]
    i2, i3 = (track.frames.index(cap.camera[r]["frame"]) for r in (2, 3))
    assert track.flight_s[i3] == [0.0] * 3
    assert track.bone_r[2][i3] == track.bone_r[2][i2] and track.flight_t[i3] == track.flight_t[i2]
    # before the first drawn tick the joints sit at rest
    assert track.bone_t[1][0] == F.view_point([0, 0, 500.0])


def test_the_hide_mask_becomes_per_mesh_visibility_one_tick_late():
    mdl, _owner = model()
    cap = capture_of({2: tick(*chain()), 3: tick(*chain(), hide=1), 4: tick(*chain(), hide=3), 5: tick(*chain()),
                      6: tick(*chain())})
    # the plugin draws tick n with the mask recorded on tick n-1 (Ramuh f91/f92, f103/f104)
    assert [CR.hide_in_force(cap, r) for r in range(7)] == [0, 0, 0, 0, 1, 3, 0]
    track, _doc, _g = written(cap, mdl)
    f = [cap.camera[r]["frame"] for r in range(8)]
    vis = CR.visibility(track, 2)
    assert vis == {0: [[f[0], True], [f[4], False], [f[6], True]], 1: [[f[0], True], [f[5], False], [f[6], True]]}
    assert CR.visibility(written(capture_of({2: tick(*chain())}), mdl)[0], 2) == {}    # nothing ever hidden


def test_the_document_carries_the_creature_on_the_cameras_time_base():
    mdl, _owner = model()
    cap = capture_of({2: tick(*chain()), 3: tick(*chain())})
    track, doc, gltf = written(cap, mdl)
    an = gltf["animations"]
    assert len(an) == 1 and an[0]["name"] == GLB.ANIMATION
    assert len({s["input"] for s in an[0]["samplers"]}) == 1 and {s["interpolation"] for s in an[0]["samplers"]} == {"STEP"}
    nodes = gltf["nodes"]
    assert gltf["skins"][0]["skeleton"] == doc.flight and doc.flight in gltf["scenes"][0]["nodes"]
    assert nodes[doc.flight]["children"] == [0] and nodes[0]["children"] == [1] and nodes[1]["children"] == [2]
    assert {(c["target"].get("node"), c["target"]["path"]) for c in an[0]["channels"]} >= \
        {(doc.flight, p) for p in ("translation", "rotation", "scale")} | {(2, "scale")}
    assert any("camera" in n for n in nodes) and len(an[0]["channels"]) == 3 + 3 + 3 * 3
    assert all(m["doubleSided"] is False for m in gltf["materials"])          # the plugin culls back faces
    assert F.is_view_only(gltf)
    with pytest.raises(ValueError, match="other frames"):
        GLB.cast_document(CAM.camera_track(cap.camera)[0][1:], effect=1, creature=CR.attach(mdl, track))


def test_the_round_trip_exports_keep_their_double_sided_materials(tmp_path):
    from ff9mapkit.models import gltf as G
    mdl, _owner = model()
    g, _info = G.build_model_gltf(mdl, [], _gltf_io.GltfBuffer())
    assert all(m["doubleSided"] is True for m in g["materials"])           # only the view output changes


def test_a_capture_with_a_bone_count_of_another_creature_is_refused():
    mdl, _owner = model()
    cap = capture_of({2: tick(*chain())})
    with pytest.raises(ValueError, match="3 bones; the creature has 2"):
        CR.bake(cap, keys_of(cap), dict(mdl, bones=mdl["bones"][:2]))
    with pytest.raises(ValueError, match="layout"):
        CR.bake(cap, keys_of(cap), mdl, layout="tree")


# ================================================================ the export, end to end
def _creature_capture(tmp_path, ticks):
    from tests import test_summon_compose as TC
    import hashlib
    blob = TC.build_both_container()                             # the kit's synthetic creature: 1 bone, 1 mesh
    rows = SY.creature(SY.orbit_rows(10), ticks)
    cap = CAP.build(SY.result(rows, effect=999), container_sha256=hashlib.sha256(blob).hexdigest(),
                    container_source="synthetic", kit_version="test", container=blob,
                    bone_count=CAST.creature_bone_count(blob))
    return CAP.write(cap, tmp_path / "ef999_r0_player.ff9cast")


def test_export_writes_the_creature_its_hidden_frames_and_says_what_it_holds(tmp_path):
    one = (scl(rot(1, 0.3), 0.5), (0, -1000, 8000))
    ticks = {i: {"anchor": SY.words(*one), "bones": [SY.words(*one)], "hide": 1 if i == 5 else 0} for i in (3, 4, 5, 6)}
    res = CAST.export_cast(_creature_capture(tmp_path, ticks))
    side = MAN.loads(res["view"].read_text(encoding="utf-8"))
    assert side["creature"] == {"flight_node": CR.FLIGHT_NODE, "bones": 1, "meshes": 1, "drawn_frames": 4}
    (node, runs), = side["mesh_visibility"].items()
    # recorded on row 5 (frame 6), drawn hidden on row 6 (frame 7), visible again when nothing is drawn
    assert node.startswith("mesh0") and runs == [[1, True], [7, False], [8, True]]
    gltf, _blob = _gltf_io.read_glb(res["glb"])
    names = [n.get("name") for n in gltf["nodes"]]
    assert CR.FLIGHT_NODE in names and GLB.CAMERA_NODE in names and F.is_view_only(gltf)
    assert all(m["doubleSided"] is False for m in gltf["materials"]) and gltf.get("images")   # textured


def test_the_cli_reports_the_creature(tmp_path, capsys):
    from ff9mapkit import cli
    one = (scl(rot(1, 0.3), 0.5), (0, -1000, 8000))
    ticks = {i: {"anchor": SY.words(*one), "bones": [SY.words(*one)], "hide": 1 if i == 4 else 0} for i in (3, 4, 5)}
    cap = _creature_capture(tmp_path, ticks)
    assert cli.main(["summon-view", "export", "--capture", str(cap), "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "creature: 1 bones, 1 meshes, drawn on 3 frames; 1 mesh(es) hidden on some frames" in out


def test_a_camera_only_capture_still_exports_and_says_so(tmp_path):
    cap = CAP.build(SY.result(SY.orbit_rows(6)), container_sha256="ab" * 32, container_source="s", kit_version="t")
    res = CAST.export_cast(CAP.write(cap, tmp_path / "ef227_r0_player.ff9cast"))
    assert res["creature"] is None and any("camera only" in n for n in res["notes"])
    assert "creature" not in json.loads(res["view"].read_text(encoding="utf-8"))


def test_the_camera_only_note_says_why_and_whether_a_recapture_helps():
    import hashlib
    from tests import test_summon_compose as TC
    blob = TC.build_both_container()
    plain = CAP.build(SY.result(SY.orbit_rows(4)), container_sha256="ab" * 32, container_source="s",
                      kit_version="t")
    old = CAP.Capture(dict(plain.manifest, minor=0), plain.camera)
    assert "summon-view make --ef 227" in CAST.camera_only_note(old)   # a pre-creature capture: yes
    nocre = CAP.build(SY.result(SY.orbit_rows(4)), container_sha256=hashlib.sha256(b"no creature").hexdigest(),
                      container_source="s", kit_version="t", container=b"no creature")
    assert "carries no summoned creature" in CAST.camera_only_note(nocre)
    assert "--recapture" not in CAST.camera_only_note(nocre)           # recapturing cannot add one
    nocont = CAP.Capture(plain.manifest, plain.camera, summon=[{}] * 4)
    assert "not its container" in CAST.camera_only_note(nocont)
    full = CAP.build(SY.result(SY.orbit_rows(4)), container_sha256=hashlib.sha256(blob).hexdigest(),
                     container_source="s", kit_version="t", container=blob)
    assert "did not read the creature" in CAST.camera_only_note(full)
    slot = CAP.Capture(full.manifest, full.camera, summon=[{}] * 4, container=blob)
    assert "summon slot but no bones" in CAST.camera_only_note(slot)


def test_the_remake_command_is_the_run_that_made_the_capture():
    cap = CAP.build(dict(SY.result(SY.orbit_rows(4)), roll=2, caster="enemy"), container_sha256="ab" * 32,
                    container_source=r"C:\edits\ef227_reskin.bin", kit_version="t")
    assert CAST.remake_command(cap) == r'ff9mapkit summon-view make --ef 227 --roll 2 --caster enemy --from "C:\edits\ef227_reskin.bin"'
    stock = CAP.build(SY.result(SY.orbit_rows(4)), container_sha256="ab" * 32,
                      container_source=r"D:\Steam\FINAL FANTASY IX\x64\FF9_Data\resources.assets", kit_version="t")
    assert CAST.remake_command(stock) == "ff9mapkit summon-view make --ef 227"
    old = CAP.Capture(dict(cap.manifest, minor=0), cap.camera)
    assert "--roll 2 --caster enemy" in CAST.camera_only_note(old) and "if the effect has one" in CAST.camera_only_note(old)


def test_an_export_that_cannot_write_the_creature_says_how_to_recapture(tmp_path):
    from tests import test_summon_compose as TC
    import hashlib
    blob = TC.build_both_container()                                   # a 1-bone creature
    one = (scl(rot(1, 0.3), 0.5), (0, -1000, 8000))
    rows = SY.creature(SY.orbit_rows(6), {3: {"anchor": SY.words(*one), "bones": [SY.words(*one)] * 3}})
    cap = CAP.build(SY.result(rows, effect=999), container_sha256=hashlib.sha256(blob).hexdigest(),
                    container_source="s", kit_version="t", container=blob, bone_count=3)
    with pytest.raises(CAST.CastError, match="--recapture makes a new capture"):
        CAST.export_cast(CAP.write(cap, tmp_path / "ef999_r0_player.ff9cast"))


def test_a_build_pinned_without_the_creature_offsets_still_makes_a_camera_cast(tmp_path, monkeypatch):
    from ff9mapkit import sfxplugin
    from ff9mapkit.sfxhost import child, stage
    from tests import test_summon_compose as TC
    sha = "5e01f899e9090fc720f4fd563648f216f5f1f088c902d0f80aa04d34f31d43cd"
    pin = sfxplugin.PINNED_BUILDS[sha]
    monkeypatch.setitem(sfxplugin.PINNED_BUILDS, sha, dict(pin, host={"seed": pin["host"]["seed"]}))

    class Staged:
        sha256, dir = sha, tmp_path
    asked = {}

    def run(blob, effnum, staged, **kw):
        asked.update(kw)
        return dict(SY.result(SY.orbit_rows(6), effect=effnum), plugin_sha256=sha)
    monkeypatch.setattr(stage, "stage", lambda game, cache=None: Staged())
    monkeypatch.setattr(child, "run", run)
    game = tmp_path / "game"
    game.mkdir()
    _p, cap, _r = CAST.capture_effect(999, game=game, out=tmp_path / "o", container=TC.build_both_container(),
                                      container_source="t")
    assert asked["bone_count"] is None and cap.summon is None          # not refused: the camera alone
    assert "no measured creature offsets" in CAST.camera_only_note(cap)


def test_the_sidecar_refuses_a_malformed_visibility_track():
    base = dict(effect=1, glb="x_cast.glb", frame_start=1, frame_end=9, camera_node="c")
    MAN.make(**base, mesh_visibility={"mesh0": [[1, True], [4, False]]})
    for bad in ({"m": []}, {"m": [[4, True], [1, False]]}, {"m": [[1, 1]]}, {"m": [[True, False]]}, ["m"]):
        with pytest.raises(ValueError, match="mesh_visibility"):
            MAN.make(**base, mesh_visibility=bad)
