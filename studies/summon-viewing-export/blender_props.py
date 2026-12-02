r"""S7 -- BLENDER-P: the written cast's PROPS as Blender 5.1 makes and evaluates them, against the written file.

bpy-free (numpy + stdlib: Blender bundles numpy). ``blender_cast_check.py`` -- run INSIDE Blender by
``view_gates.py g5`` -- reads what Blender made into plain arrays and tallies them here; ``gate_props.blender_payload``
says what the WRITTEN file holds (read as a viewer reads it, ``gate_props.PropsWritten``: each channel on its own
input, STEP); :func:`verdict` judges the tally. The premises the export rests on (DESIGN R5b, "glb, manifest,
add-on"), read in the importer's own source (``io_scene_gltf2/blender/imp``, 5.1) and checked here on the real casts:

* THE OBJECTS -- one MESH object per written prop node, found by its view-only stamped name (Blender's ``.001``
  taken): as many as written, none missing, none extra.
* THE VERTICES -- no weld, no drop. THE IMPORTER'S ORDER (``gate_props.importer_order``: ``merge_vertices`` is off
  by default and Import Cast passes nothing, so each primitive appends the vertices its indices use, ascending) gives
  the count and each vertex's rest position, exactly -- an EXPLODED family's co-located corners stay apart (they part
  in the morph targets: a weld would carry them together).
* THE WINDING -- every Blender polygon is a written triangle wound the same way, none reversed and none invented;
  every written triangle is kept but a DEGENERATE one (a corner repeated: no area) -- the importer calls
  ``Mesh.validate``, which also deletes a polygon whose vertex set another already has, so a two-sided pair of
  single-sided faces on shared vertices would lose its TWIN, the side the game draws from behind (Ark's 487, before
  THE TWIN LAW, ``props.py``). Blender draws a negative-determinant object's front faces clockwise (``OB_NEG_SCALE``),
  glTF's determinant rule -- so a MIRRORED node's flipped mesh shows the faces the game draws (THE MIRROR LAW).
* THE KEYS -- each node's own channels as written: STEP read as CONSTANT, on integer frames (within THE KEY-TIME
  TOLERANCE, :func:`off_integer`: float32's step at the key's time), each channel with ITS OWN key count (never
  resampled onto a shared input, never densified); the morph weights likewise, one curve per target.
* THE SWEEP -- at EVERY key frame, every node: HIDDEN where written hidden (every world axis at scale 0), shown
  elsewhere, its determinant's sign the written one's (a MIRRORED key < 0, a FLATTENED key 0, a plain one > 0); the
  shape-key values ONE-HOT on the written target (all 0 on the base) -- a FOLD node's (R5c S9: one shape key per fold
  quad, several collapsed at once) the written weights, value for value.
* THE WORLD -- at sampled keys per node (shown keys spread over its run, its distinct morph targets, a flattened key,
  the hidden keys around and inside its run), the evaluated world vertices (shape keys applied) within ``TOL`` of the
  node's posed span of the written ones -- the polar TRS rebuilding the draw's matrix, as Blender composes it.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence

import numpy as np

#: THE WORLD's bar: Blender's evaluated world vertices sit within this share of the node's posed span (the diagonal of
#: its posed box; a hidden key takes the node's largest shown span) of the written ones -- the DESIGN's
TOL = 1e-4
#: ... a span never under one native unit (glTF ``frame.SCALE``): a node posed smaller is judged on that
SPAN_MIN = 0.01
#: an object whose every world axis is shorter than this is at scale 0 (``blender_cast_check.SCALE0``)
SCALE0 = 1e-9
#: a FLATTENED key's determinant is 0: its scaled column is exactly zero in float32, so the product is too
FLAT_DET = 1e-12
#: a shape-key value reads its written weight (0 or 1) within this
WEIGHT_TOL = 1e-6
#: glTF Y-up -> Blender Z-up, as the importer converts a location (``locs_batch_gltf_to_blender``): (x, -z, y)
TO_BLENDER = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
#: a node-key's state (``gate_props.blender_payload``): hidden (scale 0); shown with a positive determinant, a
#: negative one (MIRRORED), or 0 (FLATTENED: an axis at scale 0)
HIDDEN, FRONT, MIRROR, FLAT = 0, 1, -1, 2
#: a sampled node-key's kind, in the order a key is named by (the first that holds)
KINDS = ("hidden", "flattened", "mirrored", "morph", "plain")
#: a glTF channel path -> Blender's f-curve data path and its curve count
CURVES = {"translation": ("location", 3), "rotation": ("rotation_quaternion", 4), "scale": ("scale", 3)}
#: THE KEY-TIME TOLERANCE: a key reads on an integer frame within ``KEY_FRAME_TOL`` frames, or within ``KEY_ULPS``
#: float32 steps of its TIME (in frames), whichever is larger. The cast writes each key's time as float32 seconds
#: (``frame / 15``) and Blender keeps a key's frame as float32 too: past 128 s (frame 1920) float32's step is 2^-16 s,
#: 2.3e-4 frames at 15 fps, so a fixed 1e-4 bar would call an integer key off (measured: frames 1925-5999, 153 of
#: 6,000, read up to 2.4e-4 off through float32 seconds and a float32 frame; with this tolerance none). Ark ends at
#: frame 1746, under it: the nine read 0 off either way.
KEY_FRAME_TOL, KEY_ULPS = 1e-4, 4


def key_frame_tol(frame: float, fps: float) -> float:
    """THE KEY-TIME TOLERANCE at ``frame`` (in frames) for a scene at ``fps``."""
    t = abs(float(frame)) / float(fps)
    return max(KEY_FRAME_TOL, KEY_ULPS * float(fps) * float(np.spacing(np.float32(t))))


def off_integer(frame: float, fps: float) -> bool:
    """A key's frame is OFF an integer frame: further from the nearest than :func:`key_frame_tol` allows."""
    return abs(float(frame) - round(float(frame))) > key_frame_tol(frame, fps)


def cycle(t: Sequence[int]) -> tuple[int, ...]:
    """A polygon's vertex cycle from its smallest vertex, its orientation kept."""
    t = tuple(int(v) for v in t)
    k = t.index(min(t))
    return t[k:] + t[:k]


def reversed_cycle(t: Sequence[int]) -> tuple[int, ...]:
    """The same polygon wound the other way."""
    t = tuple(int(v) for v in t)
    return cycle((t[0],) + t[:0:-1])


def polygons(written: Iterable[Sequence[int]], blender: Iterable[Sequence[int]]) -> dict[str, int]:
    """THE WINDING: Blender's polygons (vertex tuples in loop order) against the written triangles (in Blender's
    vertex indices: ``gate_props.importer_order``) -> the counts: ``kept`` (a written triangle, wound the same way),
    ``reversed`` (one wound the other way), ``invented`` (no written triangle); and the written triangles Blender lacks
    -- ``degenerate`` (a corner repeated: no area, nothing lost), ``duplicate`` (a repeat of one it kept, wound the
    same way), ``twin`` (one it kept wound the OTHER way: the side the game draws from behind -- what ``Mesh.validate``
    drops from a two-sided pair on shared vertices, before THE TWIN LAW) and ``other``."""
    want = Counter(cycle(t) for t in written)
    n_written = sum(want.values())
    kept = set()
    out = Counter()
    for t in blender:
        c = cycle(t)
        if want[c] > 0:
            want[c] -= 1
            out["kept"] += 1
            kept.add(c)
        elif want[reversed_cycle(t)] > 0:
            want[reversed_cycle(t)] -= 1
            out["reversed"] += 1
        else:
            out["invented"] += 1
    for c, n in want.items():
        if n <= 0:
            continue
        kind = ("degenerate" if len(set(c)) < 3 else "duplicate" if c in kept
                else "twin" if reversed_cycle(c) in kept else "other")
        out[kind] += n
    return {k: out.get(k, 0) for k in ("kept", "reversed", "invented", "degenerate", "duplicate", "twin", "other")} | \
        {"written": n_written}


def key_counts_off(expected: dict[str, int], got: dict[str, list[int]], comps: dict[str, int]) -> list[str]:
    """THE KEYS of one datablock: ``expected`` its written key count per Blender data path, ``got`` the key count of
    each of its own f-curves per data path, ``comps`` the curves a path has -> the paths that differ (a missing or
    extra path, a curve too few or too many, a count resampled or densified)."""
    off = [p for p in sorted(set(expected) | set(got))
           if sorted(got.get(p, [])) != [expected.get(p, -1)] * comps.get(p, 1)]
    return off


def world_error(co: np.ndarray, matrix: np.ndarray, want: np.ndarray) -> float:
    """The largest distance of Blender's evaluated vertices ``co`` (object-local, shape keys applied) through its
    world ``matrix`` (4x4) from the written world vertices ``want`` (Blender coordinates)."""
    m = np.asarray(matrix, float)
    w = np.asarray(co, float).reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    return float(np.linalg.norm(w - np.asarray(want, float).reshape(-1, 3), axis=1).max()) if len(w) else 0.0


def weights_read(values: Sequence[float], target: int) -> tuple[bool, bool]:
    """One node-key's shape-key values (the basis left out) against its written target (``-1``: the base) ->
    (they equal the written one-hot vector, they ARE one-hot or all 0)."""
    v = np.asarray(values, float)
    want = np.zeros(len(v))
    if target >= 0:
        if target >= len(v):
            return False, False
        want[target] = 1.0
    equal = bool(len(v) == 0 or np.abs(v - want).max() <= WEIGHT_TOL)
    ones = int((np.abs(v - 1.0) <= WEIGHT_TOL).sum())
    zeros = int((np.abs(v) <= WEIGHT_TOL).sum())
    return equal, ones + zeros == len(v) and ones <= 1


class Sweep:
    """The tally of THE SWEEP and THE WORLD over one cast (``blender_cast_check`` feeds it node-key by node-key)."""

    def __init__(self):
        self.n = Counter()
        self.world_worst: dict[str, tuple[float, str | None, int | None]] = {}
        self.world_n = Counter()
        self.bad: list[list] = []

    def state(self, name: str, frame: int, code: int, scale0: bool, det: float) -> None:
        """One node-key's world matrix: hidden where written hidden, shown elsewhere with the written sign."""
        n = self.n
        n["node_keys"] += 1
        if code == HIDDEN:
            n["hidden"] += 1
            n["hidden_ok"] += scale0
            ok = scale0
        else:
            n["shown"] += 1
            n["shown_ok"] += not scale0
            kind = {FRONT: "front", MIRROR: "mirrored", FLAT: "flattened"}[code]
            sign = det > FLAT_DET if code == FRONT else det < -FLAT_DET if code == MIRROR else abs(det) <= FLAT_DET
            n[kind] += 1
            n[kind + "_ok"] += sign
            ok = sign and not scale0
        if not ok and len(self.bad) < 12:
            self.bad.append([name, frame, "state", code, bool(scale0), det])

    def weights(self, name: str, frame: int, values: Sequence[float], target: int) -> None:
        equal, one_hot = weights_read(values, target)
        self.n["weights"] += 1
        self.n["weights_ok"] += equal
        self.n["one_hot"] += 1
        self.n["one_hot_ok"] += one_hot
        if not equal and len(self.bad) < 12:
            self.bad.append([name, frame, "weights", target, [round(float(v), 6) for v in values][:8]])

    def fold_weights(self, name: str, frame: int, values: Sequence[float], want: Sequence[float]) -> None:
        """R5c S9: a FOLD node's shape-key values against its written weights, value for value (never one-hot)."""
        v, w = np.asarray(values, float), np.asarray(want, float)
        equal = bool(len(v) == len(w) and (len(v) == 0 or np.abs(v - w).max() <= WEIGHT_TOL))
        self.n["weights"] += 1
        self.n["weights_ok"] += equal
        if not equal and len(self.bad) < 12:
            self.bad.append([name, frame, "fold weights", [round(float(x), 6) for x in w][:8],
                             [round(float(x), 6) for x in v][:8]])

    def world(self, name: str, frame: int, kind: str, err: float | None, span: float) -> None:
        """One sampled node-key: ``err`` None when Blender's evaluated vertex count is not the written one."""
        self.n["samples"] += 1
        self.world_n[kind] += 1
        if err is None:
            self.n["world_count_off"] += 1
            if len(self.bad) < 12:
                self.bad.append([name, frame, "vertex count", kind])
            return
        rel = err / max(span, SPAN_MIN)
        if rel > self.world_worst.get(kind, (-1.0,))[0]:
            self.world_worst[kind] = (rel, name, frame)

    def report(self) -> dict:
        n = self.n
        worst = max(self.world_worst.values(), default=(0.0, None, None))
        return {"node_keys": n["node_keys"], "hidden": [n["hidden_ok"], n["hidden"]], "shown": [n["shown_ok"], n["shown"]],
                "front": [n["front_ok"], n["front"]], "mirrored": [n["mirrored_ok"], n["mirrored"]],
                "flattened": [n["flattened_ok"], n["flattened"]], "weights": [n["weights_ok"], n["weights"]],
                "one_hot": [n["one_hot_ok"], n["one_hot"]], "samples": n["samples"],
                "world_count_off": n["world_count_off"], "world_worst": worst[0], "world_worst_at": list(worst[1:]),
                "world_by_kind": {k: [self.world_n[k], self.world_worst[k][0] if k in self.world_worst else None]
                                  for k in KINDS if self.world_n[k]},
                "bad": self.bad}


def verdict(rep: dict, expect: dict) -> dict[str, bool]:
    """S7's verdict on Blender's report of the written props (``blender_cast_check``'s ``props_check``) against what
    the payload says was written (``gate_props.blender_payload``'s ``expect``) -> {part: passed}. Every count must be
    the written count: a node-key Blender never evaluated is a failure, never a pass."""
    v, pg, k, s, w = rep["vertices"], rep["polygons"], rep["keys"], rep["shape_keys"], rep["sweep"]
    mir, flat = w["mirrored"], w["flattened"]
    return {
        "objects": rep["objects"] == rep["written"] == expect["nodes"] and rep["n_missing"] == 0 and rep["n_extra"] == 0,
        "vertices": (v["n_off"] == 0 and v["blender"] == v["importer"] == expect["importer_vertices"]
                     and v["rest_worst"] is not None and v["rest_worst"] <= TOL),
        "polygons": (pg["reversed"] == pg["invented"] == pg["duplicate"] == pg["twin"] == pg["other"] == 0
                     and pg["kept"] == pg["blender"] and pg["kept"] + pg["degenerate"] == pg["written"]
                     and pg["written"] == expect["triangles"]),
        "keys": k["interpolations"] == ["CONSTANT"] and k["non_integer"] == 0 and k["n_off"] == 0 and k["nodes"] > 0,
        "shape_keys": (s["nodes"] == expect["morph_nodes"] and s["n_off"] == 0 and s["non_integer"] == 0
                       and s["interpolations"] == (["CONSTANT"] if expect["morph_nodes"] else [])),
        "hidden": (w["hidden"] == [expect["hidden"]] * 2 and w["shown"] == [expect["shown"]] * 2
                   and w["node_keys"] == expect["hidden"] + expect["shown"]),
        "det": (w["front"][0] == w["front"][1] and mir == [expect["mirrored"]] * 2
                and flat == [expect["flattened"]] * 2),
        # every morph node's keys read their written weights; a snapshot node's one-hot (a FOLD node's, R5c S9, are not)
        "weights": (w["weights"] == [expect["weight_keys"]] * 2
                    and w["one_hot"] == [expect.get("one_hot_keys", expect["weight_keys"])] * 2),
        "world": (w["samples"] == expect["samples"] and w["world_count_off"] == 0 and w["world_worst"] <= TOL
                  and rep["multi_bone"] == expect["multi_bone"]),
    }


__all__ = ["CURVES", "FLAT", "FLAT_DET", "FRONT", "HIDDEN", "KEY_FRAME_TOL", "KEY_ULPS", "KINDS", "MIRROR", "SCALE0",
           "SPAN_MIN", "TOL", "TO_BLENDER", "WEIGHT_TOL", "Sweep", "cycle", "key_counts_off", "key_frame_tol",
           "off_integer", "polygons", "reversed_cycle", "verdict", "weights_read", "world_error"]
