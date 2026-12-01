r"""THE CREATURE -- the summoned creature in the cast ``.glb``, exactly where the plugin drew it, tick by tick.

The plugin composes the creature's bones into each tick's packet arena: one world MATRIX per bone (9 fp12
rotation words, 3 translation integers), the creature's vertices drawn as ``R_k v + t_k`` through the GTE.
The capture keeps those matrices (``sfxhost.capture``'s ``bones`` table). This module writes them back as
a skinned, textured creature whose every joint lands on its native matrix.

THE DRAWN GATE (:func:`drawn`)
------------------------------
A tick draws the creature when its bone block lies in THIS tick's packet arena AND is new: the block's
address moved since the last tick, or the summon's MOTION-FRAME counter changed to a non-zero value. The
arena halves alternate, so a block composed two ticks ago still lies inside this tick's range: on
Bahamut's frames 416-516 an in-arena test alone passed garbage blocks (column norms near 10, a root at
2e9). An address test alone misses a draw that lands at the same address two ticks later, after one
skipped tick -- Ark f786, a real draw (11/11 faces on its primitives), where the counter restarts 24 -> 1.
The counter is extra evidence, not a per-draw tick: it holds on many draws (313 of Ark's 607), so a
same-address redraw with the counter held is still missed -- measured once, Ark f1378, with nothing on
screen. Against projection (every face through the captured camera matched within 1 px to the captured
primitives, hidden meshes skipped) the gate agrees on every scorable tick of Bahamut, Ramuh, Leviathan,
Shiva, Madeen and Ark. The retired 2% "fresh" rule dropped 209 of Leviathan's 244 visible ticks.

THE BAKE (:func:`bake`)
-----------------------
* The FLIGHT, one non-joint node (``ff9_cast_flight``) above the root bone, carries a uniform similarity
  taken from the summon's anchor MATRIX (``SummonData+0x40``): translation, rotation, and a uniform scale
  that is NEGATIVE on mirrored ticks (Bahamut 153-177) and ZERO while the creature is not drawn. Blender's
  importer makes the deepest common ancestor of a skin's joints its armature OBJECT: the flight is it.
* Each joint's local is solved against its parent's COMPOSED written world and written as rotation x axis
  scale (``Q diag(s)``, :func:`axis_decompose`; exact for orthogonal columns, a mirror being one negative
  axis). The parent is the FF9 one: the plugin composes its bones down that chain, and Leviathan's
  per-bone non-uniform scale shears its WORLD matrices (0.052 off orthogonal) while its chained locals stay
  clean (0.005), so only the chain holds it. A joint hangs from the flight instead only where its chain is
  materially off and the flight halves that, voted over the ticks where the creature is drawn at least
  ROUGH_SCALE of its size: Madeen's bone 0 holds junk words on frames 199-209 (it carries no vertex), so
  its children hang from the flight. A parent squashed flat on one tick still carries its children: the
  local is solved in the parent's remaining axes and keeps its previous value along the flat one.
* Blender keeps a per-bone non-uniform scale exactly: its bone-direction heuristic turns each edit bone by
  a signed axis permutation, which only permutes the scale's components, and a bone inheriting a
  non-uniformly scaled parent composes the full matrix (Leviathan in Blender: 0.049% of its size).

THE HIDE MASK: bit ``i`` of the summon data's u32 hides mesh ``i`` (Ramuh: 0x1 hides mesh 0, 0x6 meshes 1
and 2; the plugin then draws none of those faces), ONE TICK LATE: a draw uses the mask recorded on the
previous tick (:func:`hide_in_force`). glTF cannot animate a mesh's visibility in Blender 5.1 (no
``KHR_node_visibility``), so :func:`visibility` gives a per-mesh track the ``.view.json`` carries and the
add-on keys.

Pure Python: the kit's base install has no numpy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from ...models._gltf_io import FLOAT, GltfBuffer
from . import frame as F
from .camera import matrix_from_quat, quat_from_matrix

__all__ = ["FLIGHT_NODE", "ROUGH_LIMIT", "ROUGH_SCALE", "LAYOUTS", "drawn", "drawn_at", "hide_in_force",
           "axis_decompose",
           "similarity", "Track",
           "bake", "visibility", "rest_world", "creature_model", "CreaturePart", "attach"]

FLIGHT_NODE = "ff9_cast_flight"
#: below this the anchor (or bone 0) has collapsed: the tick's creature is drawn at a point -- scale 0
_COLLAPSED = 1e-4
_EPS = 1e-9

Mat = List[List[float]]
Vec = List[float]


# ---------------------------------------------------------------- the drawn gate
def drawn(s: Optional[dict], prev: Optional[dict] = None) -> bool:
    """Whether a capture ``summon`` record says the plugin drew the creature on that tick: a block read
    from this tick's arena that is NEW -- its address moved since the last tick, or the motion-frame
    counter changed to a non-zero value (``prev`` is the previous tick's record; without it only the
    address can say). The counter is EXTRA evidence for a redraw at the same address -- Ark's read 24 -> 1
    and 45 -> 4 -- while a motion restarting WITHOUT a draw reads 13 -> 0 over a garbage block (Madeen
    f373). It holds on many draws, so a same-address redraw with the counter held is missed (Ark f1378,
    nothing on screen)."""
    if not (s and s.get("in_arena") and s.get("bones_row", -1) >= 0):
        return False
    if s.get("moved"):
        return True
    return prev is not None and s.get("counter") != prev.get("counter") and bool(s.get("counter"))


def drawn_at(capture, row: int) -> bool:
    """:func:`drawn` for capture row ``row``, against the row before it."""
    return drawn(capture.summon[row], capture.summon[row - 1] if row > 0 else None)


def hide_in_force(capture, row: int) -> int:
    """The body-hide mask the plugin APPLIED when it drew capture row ``row``: the one recorded on the
    PREVIOUS tick. The effect program writes the mask after the creature's draw in a tick, so the value
    sampled on tick n is the one tick n+1 draws with (Ramuh: recorded 0x6 on f91 with meshes 1-2 still
    drawn, hidden from f92; recorded 0 on f103 with them still hidden, drawn from f104)."""
    return int(capture.summon[row - 1]["hide"]) if row > 0 else 0


# ---------------------------------------------------------------- small 3x3 algebra
def _m3(words: Sequence[int]) -> Mat:
    return [[words[3 * i + j] / 4096.0 for j in range(3)] for i in range(3)]


def _col(m: Mat, j: int) -> Vec:
    return [m[0][j], m[1][j], m[2][j]]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Sequence[float], b: Sequence[float]) -> Vec:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _len(v: Sequence[float]) -> float:
    return math.sqrt(_dot(v, v))


def _mul(a: Mat, b: Mat) -> Mat:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _tmul(a: Mat, b: Mat) -> Mat:
    """``a^T b``."""
    return [[sum(a[k][i] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _tvec(a: Mat, v: Sequence[float]) -> Vec:
    """``a^T v``."""
    return [sum(a[k][i] * v[k] for k in range(3)) for i in range(3)]


def _vec(a: Mat, v: Sequence[float]) -> Vec:
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def _det(m: Mat) -> float:
    return _dot(_col(m, 0), _cross(_col(m, 1), _col(m, 2)))


def axis_decompose(m: Mat) -> Tuple[Mat, Vec]:
    """``m`` -> ``(Q, s)`` with ``Q`` a proper rotation and ``m ~ Q diag(s)``: EXACT when ``m``'s columns are
    orthogonal (a rotation times a per-axis scale; a mirror is one negative ``s``). The columns are
    orthonormalised largest first; a zero column takes the axis its neighbours imply, so a bone flattened
    to a plane (or a point) still has a rotation. ``s[i]`` is column ``i`` projected on ``Q``'s axis ``i``."""
    cols = [_col(m, j) for j in range(3)]
    n = [_len(c) for c in cols]
    a, b, c = sorted(range(3), key=lambda i: -n[i])
    if n[a] < _EPS:
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], [0.0, 0.0, 0.0]
    e: List[Optional[Vec]] = [None, None, None]
    e[a] = [x / n[a] for x in cols[a]]
    v = [cols[b][i] - _dot(cols[b], e[a]) * e[a][i] for i in range(3)]
    if _len(v) < _EPS * max(1.0, n[a]):
        tmp = [1.0, 0.0, 0.0] if abs(e[a][0]) < 0.9 else [0.0, 1.0, 0.0]
        v = [tmp[i] - _dot(tmp, e[a]) * e[a][i] for i in range(3)]
    lv = _len(v)
    e[b] = [x / lv for x in v]
    e[c] = _cross(e[(c + 1) % 3], e[(c + 2) % 3])          # right-handed in index order: det Q = +1
    q = [[e[j][i] for j in range(3)] for i in range(3)]
    return q, [_dot(e[i], cols[i]) for i in range(3)]


#: a joint whose composed world is off its native matrix by more than this (relative to the flight's scale,
#: anywhere in its 3x3) on some drawn tick is not a rotation and scale of its parent there -- it is noted,
#: on ticks where the creature is drawn at least ROUGH_SCALE of its size (below that, one fp12 step of the
#: plugin's own words is already more than this: Bahamut f129, at 0.015, is off by 0.12 on rounding alone)
ROUGH_LIMIT = 0.05
ROUGH_SCALE = 0.1


def similarity(m: Mat) -> Optional[Tuple[float, Mat]]:
    """``m ~ sigma Q`` (uniform; ``sigma < 0`` for a mirror) -> ``(sigma, Q)``, or None when ``m`` has
    collapsed (``|sigma|`` below 1e-4: the creature is drawn at a point)."""
    sg = -1.0 if _det(m) < 0 else 1.0
    q, s = axis_decompose([[sg * x for x in row] for row in m])
    sigma = sg * (abs(s[0]) + abs(s[1]) + abs(s[2])) / 3.0
    return None if abs(sigma) < _COLLAPSED else (sigma, q)


# ---------------------------------------------------------------- the bake
@dataclass
class Track:
    """The creature's per-key values, all in the view frame, on the cast's key frames."""
    frames: List[int]
    #: per bone: the bone index it hangs from, or None for the flight
    parents: List[Optional[int]] = field(default_factory=list)
    flight_t: List[Vec] = field(default_factory=list)
    flight_r: List[Vec] = field(default_factory=list)
    flight_s: List[Vec] = field(default_factory=list)
    #: per bone, per key
    bone_t: List[List[Vec]] = field(default_factory=list)
    bone_r: List[List[Vec]] = field(default_factory=list)
    bone_s: List[List[Vec]] = field(default_factory=list)
    #: per key: the plugin drew the creature
    shown: List[bool] = field(default_factory=list)
    #: per key: the hide mask (0 when not drawn)
    hide: List[int] = field(default_factory=list)
    #: per bone: the worst composed-vs-native 3x3 difference over the drawn ticks (relative to the flight)
    worst: List[float] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def rest_world(model: dict) -> List[Tuple[Mat, Vec]]:
    """Each bone's REST world ``(R, t)`` in PSX space, from the model's bone list (parents first)."""
    out: Dict[str, Tuple[Mat, Vec]] = {}
    res = []
    for b in model["bones"]:
        r = matrix_from_quat(b["rot"])
        t = [float(x) for x in b["pos"]]
        if b["parent"] is not None:
            pr, pt = out[b["parent"]]
            r, t = _mul(pr, r), [pt[i] + _vec(pr, t)[i] for i in range(3)]
        out[b["name"]] = (r, t)
        res.append((r, t))
    return res


def _flight(s: dict, block: list) -> Optional[Tuple[float, Mat, Vec]]:
    """The tick's flight: the anchor, else bone 0, as ``(sigma, Q, t)`` -- None if both collapsed."""
    for r9, t3 in ([s["anchor"]] if s.get("anchor") else []) + [block[0]]:
        sim = similarity(_m3(r9))
        if sim is not None:
            return sim[0], sim[1], [float(x) for x in t3]
    return None


def _inv(m: Mat) -> Optional[Mat]:
    d = _det(m)
    if abs(d) < 1e-30:
        return None
    c = [[m[(j + 1) % 3][(i + 1) % 3] * m[(j + 2) % 3][(i + 2) % 3]
          - m[(j + 1) % 3][(i + 2) % 3] * m[(j + 2) % 3][(i + 1) % 3] for j in range(3)] for i in range(3)]
    return [[c[i][j] / d for j in range(3)] for i in range(3)]


def _fit(parent: Tuple[Mat, Vec], world: Tuple[Mat, Vec], prev: Optional[Tuple[Mat, Vec]] = None):
    """Solve a joint's local against its parent's COMPOSED written world and fit it as a node writes it:
    -> ``(Q, s, t, composed world, 3x3 error)``, or None when the parent is degenerate and there is no
    ``prev`` to complete from. The error is measured on what is written, so nothing downstream sees a
    silently wrong pose.

    A parent that is THIN on one or more axes -- squashed to a plane, a line or a point, or within a few fp12
    steps of it (under THIN of its largest axis) -- cannot be usefully inverted: its child's world lies in
    the parent's live axes, and what the local does along the thin ones the parent multiplies by (almost)
    zero. The local is solved exactly in the live axes; along the thin ones it is COMPLETED so the whole
    local is a rotation x axis scale (orthogonal columns: :func:`_complete`), nearest ``prev`` (the joint's
    previous local), so the pose holds instead of jumping. Between THIN and TRY both solutions are made
    and the one that writes the child closer is kept."""
    a = parent[0]
    vecs, sig = _right_singular(a)
    tries = []
    if sig[0] > _EPS and sig[2] > _THIN * sig[0]:
        pi = _inv(a)
        if pi is not None:
            tries.append((_mul(pi, world[0]), _vec(pi, [world[1][j] - parent[1][j] for j in range(3)])))
    if prev is not None and (sig[0] <= _EPS or sig[2] <= _TRY * sig[0]):
        tries.append(_thin_local(a, world, parent[1], prev, vecs, sig))
    best = None
    for lin, t in tries:
        q, sc = axis_decompose(lin)
        written = _mul(a, [[q[i][j] * sc[j] for j in range(3)] for i in range(3)])
        pt = _vec(a, t)
        comp = (written, [parent[1][j] + pt[j] for j in range(3)])
        err = max(abs(written[i][j] - world[0][i][j]) for i in range(3) for j in range(3))
        if best is None or err < best[4]:
            best = (q, sc, t, comp, err)
    return best


def _thin_local(a: Mat, world: Tuple[Mat, Vec], parent_t: Vec, prev: Tuple[Mat, Vec], vecs: List[Vec],
                sig: Vec) -> Tuple[Mat, Vec]:
    """The local solved in the parent's live axes (above THIN-or-TRY of its largest) and completed along
    the thin ones by orthogonality, nearest ``prev`` (:func:`_fit`)."""
    live = [i for i in range(3) if sig[0] > _EPS and sig[i] > _TRY * sig[0]]
    dead = [i for i in range(3) if i not in live]
    pl, ptl = prev
    dw = [world[1][j] - parent_t[j] for j in range(3)]
    rows, tc = [None] * 3, [0.0] * 3                           # the local in the basis of ``vecs``
    for i in live:
        u = [x / sig[i] for x in _vec(a, vecs[i])]             # left singular vector
        rows[i] = [_dot(u, _col(world[0], j)) / sig[i] for j in range(3)]
        tc[i] = _dot(u, dw) / sig[i]
    for i in dead:
        rows[i] = [_dot(vecs[i], _col(pl, j)) for j in range(3)]
        tc[i] = _dot(vecs[i], ptl)
    filled = _complete([[rows[i][j] for i in live] for j in range(3)], [[rows[i][j] for i in dead] for j in range(3)])
    for k, i in enumerate(dead):
        rows[i] = [filled[j][k] for j in range(3)]
    lin = [[sum(vecs[k][r] * rows[k][j] for k in range(3)) for j in range(3)] for r in range(3)]
    return lin, [sum(vecs[k][r] * tc[k] for k in range(3)) for r in range(3)]


def _right_singular(m: Mat) -> Tuple[List[Vec], Vec]:
    """``m``'s right singular vectors and singular values, largest first: the eigen-decomposition of
    ``m^T m`` by cyclic Jacobi rotations (a 3x3 converges in a few sweeps)."""
    s = _tmul(m, m)
    v = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]   # columns are the eigenvectors
    for _ in range(30):
        off = abs(s[0][1]) + abs(s[0][2]) + abs(s[1][2])
        if off < 1e-30 + 1e-15 * (abs(s[0][0]) + abs(s[1][1]) + abs(s[2][2])):
            break
        for p, q in ((0, 1), (0, 2), (1, 2)):
            if abs(s[p][q]) < 1e-300:
                continue
            th = 0.5 * math.atan2(2 * s[p][q], s[q][q] - s[p][p])
            c, sn = math.cos(th), math.sin(th)
            for k in range(3):                                 # s <- J^T s J, v <- v J
                skp, skq = s[k][p], s[k][q]
                s[k][p], s[k][q] = c * skp - sn * skq, sn * skp + c * skq
            for k in range(3):
                spk, sqk = s[p][k], s[q][k]
                s[p][k], s[q][k] = c * spk - sn * sqk, sn * spk + c * sqk
            for k in range(3):
                vkp, vkq = v[k][p], v[k][q]
                v[k][p], v[k][q] = c * vkp - sn * vkq, sn * vkp + c * vkq
    order = sorted(range(3), key=lambda i: -s[i][i])
    return [[v[k][i] for k in range(3)] for i in order], [math.sqrt(max(s[i][i], 0.0)) for i in order]


def _complete(live: List[Vec], start: List[Vec]) -> List[Vec]:
    """Complete a local's columns along its parent's thin axes so the columns are orthogonal (a rotation x
    axis scale, which a node holds exactly): column ``j`` is ``live[j]`` (known) + ``x[j]`` (sought), and
    ``live[i] . live[j] + x[i] . x[j] = 0`` for every pair. One thin axis gives generically two solutions
    (a global sign), or a one-parameter family where a column is already orthogonal in the live axes (the
    thin axis is the joint's own rotation axis) -- every member exact, since the parent multiplies ``x`` by
    zero; two or three thin axes leave more freedom. The completion nearest ``start`` (the previous local)
    is taken: a damped least squares (Levenberg-Marquardt, a step kept only when it lowers the objective)
    run from ``start`` and, with one thin axis, from both closed-form signs too; the best result wins. With
    fp12 words the equations are never exactly degenerate, which is why a lone closed form is not enough
    (c0 = 0.01 where the pose says 1)."""
    m = len(start[0])
    if m == 0:
        return start

    def dot(u, v):
        return sum(x * y for x, y in zip(u, v))
    pairs = ((0, 1), (0, 2), (1, 2))
    d = [dot(live[i], live[j]) for i, j in pairs]
    big = max([dot(c, c) for c in live] + [dot(c, c) for c in start] + [_EPS])
    mu = 1e-6

    def resid(x):
        return [d[k] + dot(x[i], x[j]) for k, (i, j) in enumerate(pairs)]

    def cost(x):
        return (sum(r * r for r in resid(x)) / big
                + mu * sum((x[j][k] - start[j][k]) ** 2 for j in range(3) for k in range(m)))

    def lm(x):
        lam = 1e-3
        best = cost(x)
        for _ in range(200):
            r = resid(x)
            n = 3 * m                                           # unknowns, column-major
            jac = [[0.0] * n for _ in range(3)]
            for k, (i, j) in enumerate(pairs):
                for c in range(m):
                    jac[k][i * m + c] += x[j][c]
                    jac[k][j * m + c] += x[i][c]
            flat = [x[j][c] for j in range(3) for c in range(m)]
            flat0 = [start[j][c] for j in range(3) for c in range(m)]
            jtj = [[sum(jac[k][u] * jac[k][v] for k in range(3)) / big + (mu if u == v else 0.0)
                    for v in range(n)] for u in range(n)]
            g = [sum(jac[k][u] * r[k] for k in range(3)) / big + mu * (flat[u] - flat0[u]) for u in range(n)]
            moved = False
            while lam < 1e12:
                a = [[jtj[u][v] + (lam * (jtj[u][u] + 1e-12) if u == v else 0.0) for v in range(n)] for u in range(n)]
                step = _solve(a, [-gi for gi in g])
                if step is None:
                    lam *= 10
                    continue
                cand = [[flat[j * m + c] + step[j * m + c] for c in range(m)] for j in range(3)]
                cc = cost(cand)
                if cc < best:
                    x, best, lam, moved = cand, cc, max(lam / 3, 1e-12), True
                    break
                lam *= 4
            if not moved or max(abs(s) for s in step) < 1e-14 * (1.0 + max(abs(v) for v in flat)):
                break
        return x, best

    starts = [[list(c) for c in start]]
    if m == 1:
        a_, b_, c_ = -d[0], -d[1], -d[2]
        if abs(c_) > 1e-300 and a_ * b_ / c_ > 0:              # the generic pair
            c0 = math.sqrt(a_ * b_ / c_)
            for sg in (1.0, -1.0):
                starts.append([[sg * c0], [sg * a_ / c0], [sg * b_ / c0]])
        for k, (i, j) in enumerate(pairs):                      # the family shapes: one component 0, the
            t = -d[k]                                            # other two on c_i c_j = -p_i . p_j
            r = math.sqrt(abs(t)) or math.sqrt(big)
            for sg in (1.0, -1.0):
                x = [[0.0], [0.0], [0.0]]
                x[i][0], x[j][0] = sg * r, (t / (sg * r)) if t else sg * r
                starts.append(x)
    return min((lm(s) for s in starts), key=lambda xb: xb[1])[0]


def _solve(a: List[List[float]], b: List[float]) -> Optional[List[float]]:
    """``a x = b`` by Gaussian elimination with partial pivoting (None if singular)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-300:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            if f:
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))) / m[r][r]
    return x


#: a parent axis under THIN of its largest (a few fp12 steps) is not inverted -- that would amplify the
#: child's rounding by 1/(that share) -- but solved by completion; under TRY, both are solved and the one
#: that writes the child closer wins (a squash animating through 5-30 fp12 steps sits between them)
_THIN = 8.0 / 4096.0
_TRY = 64.0 / 4096.0

#: "auto" (the cast's) / "chain" (every joint from its FF9 parent) / "flat" (every joint from the flight)
LAYOUTS = ("auto", "chain", "flat")


def bake(capture, keys_frames: Sequence[int], model: dict, *, s: float = F.SCALE,
         layout: str = "auto") -> Track:
    """The creature's track on the cast's key frames (``keys_frames``: one per key, strictly increasing,
    each a frame of the capture). Each key reads the capture row its frame first appears on.

    Each joint's local is solved against its parent's COMPOSED written world (an approximated parent does
    not pass its residual on), parents first. The parent is the FF9 one, unless the chain is materially
    off for that joint (above ROUGH_LIMIT of the creature's scale) and hanging it from the flight halves
    that. Both are measured over the same ticks, those where the creature is drawn at least ROUGH_SCALE of
    its size (fp12 rounding decides the rest: on Bahamut's f129, at 0.015, two bones scored the chain 2x
    the flight on noise alone). The choice is per cast (a glTF hierarchy is static) and ``Track.parents``
    records it. ``layout`` "chain" / "flat" force one rule: the gates' controls."""
    if layout not in LAYOUTS:
        raise ValueError("layout must be one of %s" % (LAYOUTS,))
    if capture.summon is None:
        raise ValueError("the capture holds no creature table (captured before the creature was read): "
                         "capture it again")
    nb = len(model["bones"])
    if capture.bone_count != nb:
        raise ValueError("the capture's bone blocks have %d bones; the creature has %d"
                         % (capture.bone_count, nb))
    index = {b["name"]: k for k, b in enumerate(model["bones"])}
    ff9 = [None if b["parent"] is None else index[b["parent"]] for b in model["bones"]]
    if any(p is not None and p >= k for k, p in enumerate(ff9)):
        raise ValueError("the creature's bones are not listed parents first")
    row_of = {f: i for i, f in F.strict_frames([r["frame"] for r in capture.camera])}
    rest = rest_world(model)

    # pass 0: the drawn ticks, their flights and native worlds
    ticks = []                                                  # (key, sigma, Q, t, flight affine, worlds)
    collapsed = []
    for key, f in enumerate(keys_frames):
        i = row_of[f]
        if not drawn_at(capture, i):
            continue
        blk = capture.bones_of(i)
        fl = _flight(capture.summon[i], blk)
        if fl is None:
            collapsed.append(f)
            continue
        sigma, qa, ta = fl
        ticks.append((key, sigma, qa, ta, ([[sigma * x for x in row] for row in qa], ta),
                      [(_m3(r9), [float(x) for x in t3]) for r9, t3 in blk]))
    voters = [ti for ti, tk in enumerate(ticks) if abs(tk[1]) >= ROUGH_SCALE] or list(range(len(ticks)))

    def rest_local(k, opt):
        """The joint's rest local under ``opt`` (its FF9 parent, or None for the flight): ``(lin, t)``."""
        r, t = (rest[k] if opt is None and ff9[k] is not None
                else (matrix_from_quat(model["bones"][k]["rot"]), [float(x) for x in model["bones"][k]["pos"]]))
        return r, list(t)

    # pass 1: bone by bone, parents first -- solve every drawn tick under each candidate parent, then choose
    parents: List[Optional[int]] = [None] * nb
    comp: Dict[Tuple[int, int], tuple] = {}
    locs: Dict[Tuple[int, int], tuple] = {}
    dead = set()                                                # ticks no parent can carry: shown as a point
    worst_of, rough_of = [0.0] * nb, [0.0] * nb
    moved_by = {}
    for k in range(nb):
        if ff9[k] is None or layout == "flat":
            options = [None]
        elif layout == "chain":
            options = [ff9[k]]
        else:
            options = [ff9[k], None]
        results = {}
        for opt in options:
            res, prev = {}, rest_local(k, opt)
            for ti, tk in enumerate(ticks):
                if ti in dead:
                    continue
                par = tk[4] if opt is None else comp.get((opt, ti))
                r = _fit(par, tk[5][k], prev) if par is not None else None
                res[ti] = r
                if r is not None:
                    prev = ([[r[0][i][j] * r[1][j] for j in range(3)] for i in range(3)], r[2])
            results[opt] = res

        def worst(res, over):
            vals = [res[ti][4] / abs(ticks[ti][1]) for ti in over if res.get(ti) is not None]
            return max(vals) if vals else 0.0
        choice = options[0]
        if len(options) == 2:
            chain, flight = results[options[0]], results[None]
            common = [ti for ti in voters if chain.get(ti) is not None and flight.get(ti) is not None]
            wc, wf = worst(chain, common), worst(flight, common)
            lost = [keys_frames[ticks[ti][0]] for ti in voters if chain.get(ti) is None and flight.get(ti) is not None]
            if lost or (wc > ROUGH_LIMIT and wf < 0.5 * wc):
                choice = None
                moved_by[k] = (wc, wf, lost)
        parents[k] = choice
        res = results[choice]
        worst_of[k] = worst(res, voters)
        for ti, r in res.items():
            if r is None:
                dead.add(ti)
            else:
                locs[(k, ti)] = r[:3]
                comp[(k, ti)] = r[3]
                if abs(ticks[ti][1]) >= ROUGH_SCALE:
                    rough_of[k] = max(rough_of[k], r[4] / abs(ticks[ti][1]))

    # pass 2: the keys
    tr = Track(frames=list(keys_frames), parents=parents, worst=worst_of)
    cur_bt, cur_br = [], []
    for k in range(nb):
        r, t = rest_local(k, parents[k])
        cur_bt.append(F.view_point(t, s))
        cur_br.append(F.view_quat(quat_from_matrix(r)))
    cur_bs = [[1.0, 1.0, 1.0] for _ in range(nb)]
    cur_ft, cur_fr = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
    tr.bone_t, tr.bone_r, tr.bone_s = [[] for _ in range(nb)], [[] for _ in range(nb)], [[] for _ in range(nb)]
    by_key = {tk[0]: ti for ti, tk in enumerate(ticks) if ti not in dead}
    for key, f in enumerate(keys_frames):
        ti = by_key.get(key)
        on = ti is not None
        if on:
            _key, sigma, qa, ta, _fa, _w = ticks[ti]
            cur_ft, cur_fr = F.view_point(ta, s), F.view_quat(quat_from_matrix(qa))
            for k in range(nb):
                q, sc, t = locs[(k, ti)]
                cur_bt[k], cur_br[k], cur_bs[k] = F.view_point(t, s), F.view_quat(quat_from_matrix(q)), sc
        tr.flight_t.append(cur_ft)
        tr.flight_r.append(cur_fr)
        tr.flight_s.append([sigma] * 3 if on else [0.0, 0.0, 0.0])
        for k in range(nb):
            tr.bone_t[k].append(cur_bt[k])
            tr.bone_r[k].append(cur_br[k])
            tr.bone_s[k].append(cur_bs[k])
        tr.shown.append(on)
        tr.hide.append(hide_in_force(capture, row_of[f]) if on else 0)

    if collapsed:
        tr.notes.append("the creature is drawn collapsed to a point on %d frame(s) (scale 0): %s"
                        % (len(collapsed), collapsed[:12]))
    lost = sorted(keys_frames[ticks[ti][0]] for ti in dead)
    if lost:
        tr.notes.append("on %d drawn frame(s) a bone's parent collapsed below a plane, so the creature is not "
                        "shown there: %s" % (len(lost), lost[:12]))
    off = {k: v for k, v in moved_by.items() if not v[2]}
    if off:
        tr.notes.append("bone(s) %s hang from the flight, not their FF9 parent: chained they are off by up to "
                        "%.2f of the creature's scale, from the flight %.3f"
                        % (sorted(off), max(v[0] for v in off.values()), max(v[1] for v in off.values())))
    cannot = {k: v for k, v in moved_by.items() if v[2]}
    if cannot:
        tr.notes.append("bone(s) %s hang from the flight: their FF9 parent cannot carry them on frame(s) %s"
                        % (sorted(cannot), sorted({f for v in cannot.values() for f in v[2]})[:12]))
    rough = [(k, rough_of[k]) for k in range(nb) if rough_of[k] > ROUGH_LIMIT]
    if rough:
        tr.notes.append("bone(s) %s are not a rotation and scale of their parent on some frames (worst 3x3 "
                        "off by %.2f of the creature's scale): written as the nearest"
                        % ([k for k, _ in rough], max(w for _, w in rough)))
    mirrored = [f for f, on, sc in zip(tr.frames, tr.shown, tr.flight_s) if on and sc[0] < 0]
    if mirrored:
        tr.notes.append("the creature is drawn MIRRORED on %d frame(s) (negative scale, as the plugin draws "
                        "it): %d-%d" % (len(mirrored), mirrored[0], mirrored[-1]))
    if not any(tr.shown):
        tr.notes.append("the plugin never drew the creature in this capture")
    return tr


def visibility(track: Track, mesh_count: int) -> Dict[int, List[List]]:
    """Per mesh that the hide mask ever hides: ``[[frame, visible], ...]`` at the frames its visibility
    changes (starting with the first key). Meshes never hidden are absent."""
    out: Dict[int, List[List]] = {}
    for m in range(mesh_count):
        if not any(on and (h >> m) & 1 for on, h in zip(track.shown, track.hide)):
            continue
        runs, last = [], None
        for f, on, h in zip(track.frames, track.shown, track.hide):
            vis = not (on and (h >> m) & 1)
            if vis != last:
                runs.append([f, vis])
                last = vis
        out[m] = runs
    return out


# ---------------------------------------------------------------- the glTF part
def creature_model(container: bytes, effect: int) -> Tuple[dict, List[str], int]:
    """The container's creature as the kit Model struct the cast writes: textured when its pages decode
    (``summons.export.resolve_textures``), identity rest -> ``(model, notes, mesh count)``."""
    from .. import build, export
    from .. import container as EC
    mp = EC.creature_package(container)
    if mp is None:
        raise ValueError("the container has no creature package")
    g = EC.creature_geom(container, mp)
    part_images, notes = export.resolve_textures(container, mp, True)
    model = build.adapt_model(container, g, geo="EF%03d" % effect, geo_id=0, part_images=part_images,
                              v_offsets=mp.v_offset)
    return model, list(notes), g.mesh_count


@dataclass
class CreaturePart:
    """The creature half of a cast document: the view-frame glTF of the model (flattened under the
    flight), the buffer it lives in, and its track."""
    gltf: dict
    buf: GltfBuffer
    flight: int
    joints: List[int]
    meshes: List[int]
    track: Track

    def channels(self, t_in: int) -> Tuple[list, list]:
        """``(samplers, channels)`` for the cast animation, on its shared time input ``t_in`` (sampler
        indices start at 0: the caller offsets them)."""
        samplers, channels = [], []

        def add(node, path, values, typ):
            out = self.buf.add([c for v in values for c in v], FLOAT, typ)
            samplers.append({"input": t_in, "output": out, "interpolation": "STEP"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})

        tr = self.track
        add(self.flight, "translation", tr.flight_t, "VEC3")
        add(self.flight, "rotation", tr.flight_r, "VEC4")
        add(self.flight, "scale", tr.flight_s, "VEC3")
        for k, node in enumerate(self.joints):
            add(node, "translation", tr.bone_t[k], "VEC3")
            add(node, "rotation", tr.bone_r[k], "VEC4")
            add(node, "scale", tr.bone_s[k], "VEC3")
        return samplers, channels


def attach(model: dict, track: Track, *, s: float = F.SCALE) -> CreaturePart:
    """Build the creature's view-frame glTF (``frame.build_view_gltf``), then:

    * hang the root bone -- and every bone the bake hung from the flight (``Track.parents``) -- from the new
      ``ff9_cast_flight`` node, a moved bone at its REST world transform; the bind pose, and so the inverse
      bind matrices, are unchanged;
    * the skin's ``skeleton`` is the flight; the flight replaces the root bone among the scene's roots;
    * every material is single-sided (``doubleSided: false``): the view frame keeps the plugin's front
      faces outward, and the plugin culls the back ones (the shared emitter writes True for the round trip).
    """
    buf = GltfBuffer()
    gltf, _blob, _info = F.build_view_gltf(model, (), scale=s, buf=buf)
    nodes = gltf["nodes"]
    nb = len(model["bones"])
    joints = list(gltf["skins"][0]["joints"])
    if joints != list(range(nb)) or len(track.parents) != nb:
        raise ValueError("the creature's joints are not its first %d nodes, in bone order" % nb)
    rest = rest_world(model)
    hung = []
    for k, p in enumerate(track.parents):
        if p is not None:
            continue
        hung.append(k)
        if k == 0:
            continue
        for n in nodes[:nb]:                                   # leave the FF9 parent
            if k in (n.get("children") or []):
                n["children"] = [c for c in n["children"] if c != k]
                if not n["children"]:
                    del n["children"]
        n = nodes[k]
        n.pop("rotation", None)
        n.pop("scale", None)
        n["translation"] = F.view_point(rest[k][1], s)
        q = F.view_quat(quat_from_matrix(rest[k][0]))
        if any(abs(c) > 1e-9 for c in q[:3]):
            n["rotation"] = q
    flight = len(nodes)
    nodes.append({"name": FLIGHT_NODE, "children": hung,
                  "extras": {"ff9_what": "the summon's anchor (SummonData+0x40) per tick; scale 0 = not drawn"}})
    roots = gltf["scenes"][0]["nodes"]
    roots[roots.index(joints[0])] = flight
    gltf["skins"][0]["skeleton"] = flight
    for mat in gltf.get("materials") or []:
        mat["doubleSided"] = False
    meshes = [i for i, n in enumerate(nodes) if "mesh" in n]
    return CreaturePart(gltf, buf, flight, joints, meshes, track)
