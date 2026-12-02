"""The gate's reader of the WRITTEN cast (``gate_creature.Written``) on a cast that carries props (R5b, CI 11).

A hand-built .glb, no game byte: a camera, a one-joint creature under its flight node, and the R5b prop
shapes the reader must survive -- an UNSKINNED prop mesh with morph targets, and a multi-bone prop on a SECOND
skin listed BEFORE the creature's. Its channels key on inputs of their own (sparse STEP keys, as R5b writes a
prop's track), so the reader must read each channel through its own sampler, hold the last key at or before a
frame, take the creature's skin by the flight node's name, and leave every mesh not skinned to it alone.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study tests silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io
from ff9mapkit.models._gltf_io import FLOAT, UNSIGNED_SHORT, GltfBuffer
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_creature as GC

FRAMES = [1, 2, 3, 4, 5, 6]                                   # THE KEYS: the camera's input
FLIGHT_S = [(1, 1, 1), (1, 1, 1), (2, 2, 2), (2, 2, 2), (0, 0, 0), (1, 1, 1)]
BONE_T = ([1, 4], [(0, 0, 0), (0, 10, 0)])                    # a sparse creature track: keys 1 and 4 only
PROP_T = ([1, 3, 6], [(5, 0, 0), (6, 0, 0), (7, 0, 0)])
PROP_S = ([1, 3, 6], [(1, 1, 1), (0, 0, 0), (1, 1, 1)])
PROP_W = ([2, 5], [(1.0, 0.0), (0.0, 1.0)])                   # first key AFTER frame 1: glTF clamps to it
YFOV = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
TRI = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
IDENT = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]

# node indices
CAM, BONE, FLIGHT, CMESH, PROPS, DJOINT, DMESH, PROP = range(8)


def _cast(tmp_path, *, decoy_first=True, skeleton=True, flight=True, interp="STEP"):
    """The hand-built cast glb -> its path."""
    buf = GltfBuffer()
    ins = {}

    def t_in(frames):
        key = tuple(frames)
        if key not in ins:
            ins[key] = buf.add([f / F.FPS for f in frames], FLOAT, "SCALAR", minmax=True)
        return ins[key]

    def skinned_mesh(name):
        pos = buf.add([c for v in TRI for c in v], FLOAT, "VEC3", minmax=True)
        jnt = buf.add([0] * 12, UNSIGNED_SHORT, "VEC4")
        wgt = buf.add([1.0, 0, 0, 0] * 3, FLOAT, "VEC4")
        idx = buf.add([0, 2, 1], UNSIGNED_SHORT, "SCALAR")
        return {"name": name, "primitives": [{"attributes": {"POSITION": pos, "JOINTS_0": jnt, "WEIGHTS_0": wgt},
                                              "indices": idx}]}

    pos = buf.add([c for v in TRI for c in v], FLOAT, "VEC3", minmax=True)
    tgt = [buf.add([0.0, 0.0, d] * 3, FLOAT, "VEC3", minmax=True) for d in (1.0, 2.0)]
    prop_mesh = {"name": "ff9_prop_00200", "weights": [0.0, 0.0],
                 "primitives": [{"attributes": {"POSITION": pos}, "indices": buf.add([0, 2, 1], UNSIGNED_SHORT, "SCALAR"),
                                 "targets": [{"POSITION": t} for t in tgt]},
                                {"attributes": {"POSITION": pos}, "indices": buf.add([0, 1, 2], UNSIGNED_SHORT, "SCALAR"),
                                 "targets": [{"POSITION": t} for t in tgt]}]}
    meshes = [skinned_mesh("mesh0"), skinned_mesh("ff9_prop_00100"), prop_mesh]
    creature = {"joints": [BONE], "inverseBindMatrices": buf.add(IDENT, FLOAT, "MAT4")}
    if skeleton:
        creature["skeleton"] = FLIGHT
    decoy = {"joints": [DJOINT], "skeleton": PROPS, "inverseBindMatrices": buf.add(IDENT, FLOAT, "MAT4")}
    skins = [decoy, creature] if decoy_first else [creature, decoy]
    cskin, dskin = skins.index(creature), skins.index(decoy)
    nodes = [{"name": GLB.CAMERA_NODE, "camera": 0},
             {"name": "bone000"},
             {"name": CR.FLIGHT_NODE if flight else "not_the_flight", "children": [BONE], "translation": [1.0, 2.0, 3.0]},
             {"name": "mesh0", "mesh": 0, "skin": cskin},
             {"name": "ff9_cast_props", "children": [DJOINT, DMESH, PROP]},
             {"name": "ff9_prop_joint"},
             {"name": "ff9_prop_00100_00", "mesh": 1, "skin": dskin},
             {"name": "ff9_prop_00200_00", "mesh": 2}]
    samplers, channels = [], []

    def track(node, path, frames, values, typ):
        samplers.append({"input": t_in(frames), "output": buf.add([c for v in values for c in v], FLOAT, typ),
                         "interpolation": "STEP"})
        target = {"node": node, "path": path} if node is not None else {
            "path": "pointer", "extensions": {"KHR_animation_pointer": {"pointer": "/cameras/0/perspective/yfov"}}}
        channels.append({"sampler": len(samplers) - 1, "target": target})

    track(CAM, "translation", FRAMES, [(0.0, 0.0, 10.0 + f) for f in FRAMES], "VEC3")
    track(CAM, "rotation", FRAMES, [(0.0, 0.0, 0.0, 1.0)] * len(FRAMES), "VEC4")
    track(None, "pointer", FRAMES, [(y,) for y in YFOV], "SCALAR")
    track(FLIGHT, "scale", FRAMES, FLIGHT_S, "VEC3")
    track(BONE, "translation", *BONE_T, "VEC3")
    track(PROP, "translation", *PROP_T, "VEC3")
    track(PROP, "scale", *PROP_S, "VEC3")
    track(PROP, "weights", PROP_W[0], [(w,) for v in PROP_W[1] for w in v], "SCALAR")
    track(DJOINT, "rotation", [1], [(0.0, 0.0, 0.0, 1.0)], "VEC4")   # a lone key: held on every frame
    samplers[-1]["interpolation"] = interp
    gltf = {"asset": {"version": "2.0"}, "extensionsUsed": ["KHR_animation_pointer"], "scene": 0,
            "scenes": [{"nodes": [CAM, FLIGHT, CMESH, PROPS]}],
            "nodes": nodes, "meshes": meshes, "skins": skins,
            "cameras": [{"type": "perspective", "perspective": {"yfov": YFOV[0], "aspectRatio": 4 / 3, "znear": 0.01}}],
            "animations": [{"name": GLB.ANIMATION, "samplers": samplers, "channels": channels}],
            "accessors": buf.accessors, "bufferViews": buf.bufferViews}
    path = tmp_path / "cast.glb"
    _gltf_io.write_glb(gltf, bytes(buf.blob), path)
    return path


def _held(track, frame):
    """The test's own STEP: the last key at or before ``frame``, the first before it (written out apart)."""
    frames, values = track
    best = values[0]
    for f, v in zip(frames, values):
        if f <= frame:
            best = v
    return best


def test_step_at_holds_the_last_key_and_clamps_before_the_first():
    assert [GC.step_at([2, 5], "ab", f) for f in range(1, 8)] == list("aaaabbb")
    assert GC.step_at([3], ["x"], 1) == GC.step_at([3], ["x"], 9) == "x"


def test_each_channel_is_read_through_its_own_input(tmp_path):
    W = GC.Written(_cast(tmp_path))
    assert W.frames == FRAMES and W.key_of == {f: i for i, f in enumerate(FRAMES)}
    # a sparse track keeps its own keys, and is held STEP onto every key of the cast
    assert W.tracks[(PROP, "translation")][0] == PROP_T[0]
    for i, f in enumerate(FRAMES):
        assert W.anim[(BONE, "translation")][i] == pytest.approx(_held(BONE_T, f))
        assert W.anim[(PROP, "translation")][i] == pytest.approx(_held(PROP_T, f))
        assert W.anim[(PROP, "scale")][i] == pytest.approx(_held(PROP_S, f))
        assert W.anim[(PROP, "weights")][i] == pytest.approx(_held(PROP_W, f))
        assert W.anim[(DJOINT, "rotation")][i] == pytest.approx((0, 0, 0, 1))
        assert W.anim[(FLIGHT, "scale")][i] == pytest.approx(FLIGHT_S[i])
        assert W.yfov[i] == pytest.approx(YFOV[i])
        assert W.camera(i)[2] == pytest.approx(YFOV[i])
        assert W.shown(i) == (FLIGHT_S[i] != (0, 0, 0))
    # CONTROL: the old shared-input read (sampler 0's keys) pairs the sparse outputs with the wrong frames
    assert len(W.tracks[(PROP, "translation")][1]) != len(FRAMES)
    # weights come back one tuple per key, one value per morph target
    assert W.tracks[(PROP, "weights")][1] == [pytest.approx(w) for w in PROP_W[1]]


@pytest.mark.parametrize("decoy_first", [True, False])
def test_the_creature_is_the_flight_skin_and_unskinned_meshes_are_skipped(tmp_path, decoy_first):
    W = GC.Written(_cast(tmp_path, decoy_first=decoy_first))
    assert W.skin == (1 if decoy_first else 0) and W.joints == [BONE]
    assert [m[0] for m in W.meshes] == ["mesh0"]                  # not the unskinned prop, not the decoy's
    assert len(W.ibm) == 1 and np.allclose(W.ibm[0], np.eye(4))
    for i, f in enumerate(FRAMES):
        (sk,) = W.skinned(i)
        s = np.array(FLIGHT_S[i], float)
        want = np.array([1.0, 2.0, 3.0]) + s * (np.array(_held(BONE_T, f)) + np.array(TRI))
        assert np.allclose(sk, want, atol=1e-5)


def test_a_cast_without_a_flight_has_no_creature(tmp_path):
    W = GC.Written(_cast(tmp_path, flight=False))
    assert W.skin is None and W.joints == [] and W.meshes == []
    assert not any(W.shown(i) for i in range(len(FRAMES)))
    assert W.anim[(PROP, "translation")][2] == pytest.approx(PROP_T[1][1])


def test_a_flight_no_skin_names_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no skin names the flight"):
        GC.Written(_cast(tmp_path, skeleton=False))


def test_a_sampler_that_is_not_step_is_refused(tmp_path):
    with pytest.raises(ValueError, match="STEP-only"):
        GC.Written(_cast(tmp_path, interp="LINEAR"))
