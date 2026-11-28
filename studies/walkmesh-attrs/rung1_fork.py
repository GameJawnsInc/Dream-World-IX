"""WALKMESH TRIANGLE ATTRIBUTES, RUNG 1 -- a reshaped fork keeps its donor's door strip  (studies/walkmesh-attrs/PLAN.md)

Two deploys of the SAME `import --editable` fork of stock Dali 350, both with the REBUILT walkmesh (`[walkmesh] obj`),
written by rung1_deploy.py: 30915 as the kit builds it now (the donor's attributes carried) and 30916 with the carry
off (how a reshaped fork shipped before). Both spawn the player in front of Dali's 19-triangle door strip; the push
walks him straight at its open edge.

    py tools/play.py studies/walkmesh-attrs/rung1_fork.py --label tri-rung1          # from the checkout root

  P1  30915's deployed .bgi carries the donor's attribute on every triangle (175 alt footstep, 42 door strip); 30916's
      carries none; the two meshes are the same geometry
  P2  30915's player plays Dali's own footstep pair (the import wrote [player] footstep 912 / footstep_alt 907)
  F1  on 30915 the push never takes him onto a donor strip triangle and he stops short of the edge
  F0  on 30916 (no carry) the same push carries him onto the strip -- the defect the carry removes, measured; if
      this reds, the strip is not where the push goes and F1 proves nothing
The judge is the DONOR's geometry (stock walkmesh.bgi beside the fork): a sample is "on the strip" when the triangle
under it is one of the donor's 0x80 triangles -- the same answer on both deploys, whatever their flags say.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

from ff9mapkit import build as BLD  # noqa: E402
from ff9mapkit.content import npc as N  # noqa: E402
from ff9mapkit.scene import bgi  # noqa: E402

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
LIVE = GAME / "FF9CustomMap" / "StreamingAssets" / "Assets" / "Resources"
FORK = Path(r"C:\Users\skaki\AppData\Local\Temp\claude\ca40bd927af3cc39\bb7ad021-b68f-4a6c-9dfc-a8682c8549f2\scratchpad"
            r"\rung1\fork")
EDGE = (-1301, 2315, -1109, 2471)
PUSH_FRAMES = 150


def _bgi(name):
    fbg = f"FBG_N11_{name}"
    return bgi.BgiWalkmesh.from_file(LIVE / "FieldMaps" / fbg / f"{fbg}.bgi.bytes")


def _eb(name):
    return (LIVE / "CommonAsset" / "EventEngine" / "EventBinary" / "Field" / "us" / f"EVT_{name}.eb.bytes").read_bytes()


DONOR = bgi.BgiWalkmesh.from_file(FORK / "walkmesh.bgi")
STRIP = {i for i, t in enumerate(DONOR.tris) if (t.tri_flags >> 8) & 0x80}


def _target():
    """The 19-triangle strip the push aims at: the strip component holding the triangle across EDGE's open side."""
    seed = next(t for t in DONOR.tris_at(-1205 - 8, 2393 + 10) if t in STRIP)
    comp, todo = {seed}, [seed]
    while todo:
        for n in DONOR.tris[todo.pop()].nbr:
            if n in STRIP and n not in comp:
                comp.add(n)
                todo.append(n)
    return comp


TARGET = _target()
ax, az, bx, bz = EDGE
_L = math.hypot(bx - ax, bz - az)
NX, NZ = (bz - az) / _L, -(bx - ax) / _L                   # the open side's unit normal
MX, MZ = (ax + bx) / 2, (az + bz) / 2


def on_strip(x, z, tris=None) -> bool:
    return bool(set(DONOR.tris_at(round(x), round(z))) & (STRIP if tris is None else tris))


def open_side(x, z) -> float:
    """Signed distance from the strip's open edge line: + on the open side, - past it."""
    return (x - MX) * NX + (z - MZ) * NZ


def _push_buttons(g) -> tuple:
    """The button PAIR (one vertical + one horizontal) whose combined world direction points closest along the push
    -- the strip's edge is 40 deg off any single button on this camera, and one button slid the player past it."""
    basis = g.calibrate_axes()
    want = (-NX, -NZ)
    vert = [("up", basis["v"]), ("down", (-basis["v"][0], -basis["v"][1]))]
    horz = [("right", basis["h"]), ("left", (-basis["h"][0], -basis["h"][1]))]
    best = None
    for vn, vv in vert:
        for hn, hv in horz:
            for combo, vec in (((vn,), vv), ((hn,), hv), ((vn, hn), (vv[0] + hv[0], vv[1] + hv[1]))):
                L = math.hypot(*vec) or 1.0
                d = (vec[0] * want[0] + vec[1] * want[1]) / L
                if best is None or d > best[1]:
                    best = (combo, d)
    return best


def _push(g, spawn) -> tuple:
    btns, dot = _push_buttons(g)
    g.walk_to(spawn[0], spawn[1], tolerance=30, strict=False)      # back to the spawn after the axis probes
    g.settle()
    g.wait_frames(8)
    s0 = g.settle()
    on, on_t, pts = False, False, []
    for b in btns:
        g.hold(b, PUSH_FRAMES)
    for _ in range(PUSH_FRAMES // 5 + 8):
        g.wait_frames(5)
        s = g.state
        pts.append((round(s.player_x), round(s.player_z)))
        on |= on_strip(s.player_x, s.player_z)
        on_t |= on_strip(s.player_x, s.player_z, TARGET)
    for b in btns:
        g.release(b)
    end = g.settle()
    e = (round(end.player_x), round(end.player_z))
    return "+".join(btns), dot, on, on_t, e, (round(s0.player_x), round(s0.player_z)), pts


def run(g):
    w, o = _bgi("DALIW"), _bgi("DALIO")
    cw, co = BLD._tri_attr_counts(w), BLD._tri_attr_counts(o)
    g.check(cw == {"alt_footstep": 175, "closed_to_player": 42, "closed_to_npcs": 0}
            and [t.tri_flags for t in w.tris] == [(d.tri_flags & 0xFF00) | 1 for d in DONOR.tris],
            "P1: 30915 ships the donor's attribute on every triangle", str(cw))
    g.check(not any(co.values()) and [t.vtx for t in o.tris] == [t.vtx for t in w.tris],
            "P1: 30916 (no carry) ships the same geometry with no attributes", str(co))
    fs = {(c, s) for c, *_r, s in N.player_footsteps(_eb("DALIW")) if c in (16, 17)}
    g.check(fs == {(16, 912), (17, 907)}, "P2: 30915's player plays Dali's own footstep pair (912 / 907)", str(fs))

    g.newgame()
    g.no_encounters(True)
    for fid, name, expect_block in ((30915, "F1", True), (30916, "F0", False)):
        g.warp(fid)
        spawn = (int(g.state.player_x), int(g.state.player_z))
        btn, dot, on, on_t, end, start, pts = _push(g, spawn)
        gap = open_side(*end)
        detail = (f"buttons {btn} (cos {dot:.2f} with the push), start {start} at {open_side(*start):.0f}u, end {end} "
                  f"at {gap:.0f}u from the edge line, on the TARGET strip: {on_t}, on any strip: {on}; path {pts[::6]}")
        if expect_block:
            g.check(dot > 0.9 and not on and 0 < gap < 200,
                    f"{name}: on 30915 the push is held at the carried door strip -- never on it, stopped at its edge",
                    detail)
        else:
            g.check(dot > 0.9 and on_t, f"{name}: CALIBRATION -- on 30916 (no carry) the same push walks onto that strip",
                    detail + " -- if this reds, the push never reached the strip and F1 proves nothing")
        g.shot(f"rung1-{fid}")
