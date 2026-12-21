"""AN ARCH OF REAL RING STONES (the scale pass): the Windpipe's far mouth and the Roost's cave mouth are the two ends of one
passage, so both draw their arch with this.

A ring stone (a voussoir) is a WEDGE: it touches its neighbours along joints that run square to the arch's curve, narrow
at the opening and wide at its back. The two rooms had eleven square-cornered boxes turned to the curve instead: each box
as wide at its back as at the opening, so they met at the opening and stood 25 to 60 apart at the back, a cog's teeth.
"""
import math

import numpy as np


def arch_ring(m, rng, at, right, out, half, spring, rise, *, start, stones=11, deep=118.0, front=96.0, back=60.0, key=26.0, joint=5.0, bevel=7.0, colours, value=1.0):
    """The ring round an opening whose head is half an ellipse: ``at`` its middle in plan, ``right`` and ``out`` plan unit
    vectors (along the wall; toward whoever looks at it), ``half`` its half width, ``spring`` the ellipse's own level, ``rise``
    its height over that. ``start``: the level the first stone stands on, each side (the jambs' top: its bed is level there).
    ``deep`` how far the ring runs back from the opening's edge in the wall's plane, ``front`` and ``back`` how far the
    stones stand out of the wall and run into it, ``key`` how much further up the middle stone goes."""
    R3, O3, U3 = np.append(right, 0.0), np.append(out, 0.0), np.array([0.0, 0.0, 1.0])
    o = np.append(np.asarray(at, float), 0.0)
    t0 = math.asin(min((start - spring) / rise, 0.95))
    ths = np.linspace(t0, math.pi - t0, 600)
    arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(half * np.cos(ths)), np.diff(rise * np.sin(ths))))])
    wide = 1.0 + rng.uniform(-0.09, 0.09, stones)                  # stones of unequal width
    wide[stones // 2] *= 1.06
    cuts = np.concatenate([[0.0], np.cumsum(wide)]) / wide.sum() * arc[-1]
    tc = np.interp(cuts, arc, ths)

    def curve(t):
        return np.array([half * math.cos(t), spring + rise * math.sin(t)])

    def square(t):                                                 # square to the curve; level at the two springers' beds
        v = np.array([math.cos(t) / half, math.sin(t) / rise])
        v = v / np.linalg.norm(v)
        w = min(max((min(t, math.pi - t) - t0) / 0.45, 0.0), 1.0)
        v = v * w + np.array([1.0 if t < math.pi / 2 else -1.0, 0.0]) * (1 - w)
        return v / np.linalg.norm(v)
    # the mortar: a dark sheet inside the stones, so no light comes through a joint
    ts = np.linspace(t0, math.pi - t0, 40)
    lo, dr = np.array([curve(t) for t in ts]), np.array([square(t) for t in ts])
    for h in (front - 24.0, 0.0):
        G = np.array([[o + R3 * q[0] + U3 * q[1] + O3 * h for q in lo + dr * w] for w in (5.0, deep - 14.0)])
        M_ = np.concatenate([G[0], G[1]])
        m.add(M_, np.asarray(colours[0], float) * 0.12, quads=[(j, j + 1, 41 + j, 40 + j) for j in range(39)])
    for k in range(stones):
        d = deep + float(rng.uniform(-9.0, 9.0)) + (key if k == stones // 2 else 0.0)
        a, b = tc[k], tc[k + 1]
        ts = np.linspace(a, b, 5)
        lo = np.array([curve(t) for t in ts])
        dirs = np.array([square(t) for t in ts])
        hi = lo + dirs * d
        along = hi[-1] - hi[0]
        hi = hi[0] + along * np.linspace(0, 1, 5)[:, None] + (hi - (hi[0] + along * np.linspace(0, 1, 5)[:, None])) * 0.5    # its back nearly straight
        for q in (lo, hi):                                          # the joint's half taken off each side
            e = (q[-1] - q[0]) / max(np.linalg.norm(q[-1] - q[0]), 1e-6)
            q[0] += e * joint / 2
            q[-1] -= e * joint / 2
        loop = np.concatenate([lo, hi[::-1]])                       # round the stone's face: five along the opening, five along its back
        mid = loop.mean(0)
        inner = loop + (mid - loop) * np.minimum(bevel / np.maximum(np.linalg.norm(mid - loop, axis=1), 1.0), 0.4)[:, None]
        f = front + float(rng.uniform(-7.0, 7.0))
        P = lambda q, h: o + R3 * q[0] + U3 * q[1] + O3 * h
        c = np.asarray(colours[int(rng.integers(len(colours)))], float) * value * float(rng.uniform(0.88, 1.06))
        n = len(loop)
        tilt = rng.uniform(-3.0, 3.0, 2)                            # its face a hair out of true
        fr = [P(q, f + tilt[0] * (q[0] - mid[0]) / 50.0 + tilt[1] * (q[1] - mid[1]) / 60.0) for q in inner]
        V = fr + [P(q, f - bevel) for q in loop] + [P(q, -back) for q in loop]
        q4 = [(j, j + 1, 8 - j, 9 - j) for j in range(4)]
        ring1 = [(n + j, n + (j + 1) % n, (j + 1) % n, j) for j in range(n)]
        ring2 = [(2 * n + j, 2 * n + (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
        qs = np.array(q4 + ring1 + ring2)
        if np.dot(np.cross(R3, U3), O3) > 0:                        # wound to look out of the stone
            qs = qs[:, ::-1]
        # flat faces: every quad with corners of its own
        Va = np.asarray(V)[qs].reshape(-1, 3)
        m.add(Va, np.broadcast_to(c, Va.shape) * np.repeat(np.array([1.0] * 4 + [1.04] * n + [0.94] * n), 4)[:, None], quads=np.arange(len(Va)).reshape(-1, 4))
