"""Shaping a stretch of a minted island's coast (rung C38: ``world-island --coast-edit X,Z:WIDTH:DEPTH``,
``sketch.apply_coast_edits``, ``island.build_landmass(coast_edits=)``): the ring edit, the pins that keep the rest of
the island as it was, the recipe key and the CLI.

* THE RING EDIT -- the coast point nearest the edit's point and the coast either side over WIDTH move along the
  coast's outward normals by DEPTH * cos^2(pi t / WIDTH): the whole depth at the point, nothing at the ends, zero
  slope at both; signed (out / in); refused in words when the point is off this coast, the width or depth out of
  range, or the edited ring breaks a cheap law the unedited one kept.
* THE PINS -- the unedited mint is built first and four of its draws kept: the wall's arc length (the rock U), the
  grass tiles, the meadow decals (a decal whose ground the edit takes is dropped and REPORTED) and each block's
  triangle order. No edit = the old bytes (the frozen digests); an edit = every block it does not reach byte for
  byte. Each pin is BROKEN ONCE here and the far side must then change.
* THE RECIPE KEY -- ``coast_edits`` on the [[island]] row, a key no older row carries; a row with edits is the
  command's own call.

Everything here is hermetic (no install read): meadow decals are synthetic stamps, the sea plane is left out."""
from __future__ import annotations

import collections
import json
import math

import pytest

from ff9mapkit import cli
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import grassland as G
from ff9mapkit.world import island as I
from ff9mapkit.world import islandedit as IE
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import sketch as SK
from tests.test_world_mint_outline import BLOB_MINTS, CELL_LIP_DIGESTS, mint_digest, same_libm
from tests.test_world_sketch import CRESCENT, HOOK, _stamp

BLOB = dict(center=(800.0, -672.0), base_radius=40.0, seed=5.0)
STAMPS = [_stamp(5, 5), _stamp(6, 4)]                    # two stamps that tile their boxes (placeable anywhere flat)


def _ring(kw=BLOB):
    c = kw["center"]
    return ([tuple(map(float, p)) for p in IE.outline(c, radius=kw["base_radius"], seed=kw["seed"])],
            I._blob_radii(c, kw["base_radius"], kw["seed"], 1), c)


def _on(ring, frac, out=1.0):
    k = int(frac * len(ring)) % len(ring)
    nx, nz = SK.outward_normals(ring)[k]
    return k, (ring[k][0] + out * nx, ring[k][1] + out * nz)


def _block_equal(a, b):
    return a.chan_arrays == b.chan_arrays and a.tris == b.tris


# ---------------------------------------------------------------- the ring edit
def test_the_profile_is_the_whole_depth_at_the_point_and_eases_to_nothing():
    w, d = 40.0, 6.0
    assert SK.edit_profile(0.0, w, d) == d
    for t in (w / 2, -w / 2, w, -w, 100.0):
        assert SK.edit_profile(t, w, d) == 0.0           # exactly nothing at and past the ends
    for t in (3.0, 11.0, 17.5):
        assert SK.edit_profile(t, w, d) == pytest.approx(SK.edit_profile(-t, w, d))
        assert 0.0 < SK.edit_profile(t, w, d) < d
    h = 1e-4                                             # zero slope at the point and at both ends
    for t in (0.0, w / 2 - h, -(w / 2 - h)):
        slope = (SK.edit_profile(t + h / 2, w, d) - SK.edit_profile(t - h / 2, w, d)) / h
        assert abs(slope) < 1e-3, (t, slope)
    assert SK.edit_profile(5.0, w, -d) == -SK.edit_profile(5.0, w, d)


def test_an_edit_picks_the_coast_point_nearest_its_point():
    ring, radii, c = _ring()
    k, pt = _on(ring, 0.6, out=2.0)
    r = SK.coast_edit(ring, (*pt, 32.0, 3.0), radii=radii, center=c)
    assert r["picked"] == ring[k] and SK.nearest_vertex(ring, *pt) == k
    assert r["moved"][k] == 3.0                          # the whole depth at the point it picked
    # the point may be named a world's width away (the seam): the same coast
    r2 = SK.coast_edit(ring, (pt[0] + 1536.0, pt[1], 32.0, 3.0), radii=radii, center=c)
    assert r2["ring"] == r["ring"]


@pytest.mark.parametrize("depth", [4.0, -4.0])
def test_a_positive_depth_pushes_out_and_a_negative_one_pulls_in(depth):
    ring = SK.dress(CRESCENT, seed=5.0)
    k, pt = _on(ring, 0.25)                              # the crescent's broad back
    w = 40.0
    r = SK.coast_edit(ring, (*pt, w, depth))
    out = r["ring"]
    assert (SK.area2(out) > SK.area2(ring)) == (depth > 0)
    span = SK.edit_span(ring, k, w)
    nrm = SK.outward_normals(ring, along=SK.EDIT_NORMAL_ALONG * w)
    for i, (p, q) in enumerate(zip(ring, out)):
        if i not in r["moved"]:
            assert p == q                                # every point outside the stretch: the very same floats
            continue
        assert i in span and abs(span[i]) < w / 2
        move = ((q[0] - p[0]) * nrm[i][0] + (q[1] - p[1]) * nrm[i][1])
        assert math.copysign(1.0, move) == math.copysign(1.0, depth)
        assert abs(move) == pytest.approx(abs(SK.edit_profile(span[i], w, depth)))
    assert max(abs(v) for v in r["moved"].values()) == abs(depth)


def test_refusals_say_what_is_wrong_and_mark_the_point():
    ring = SK.dress(CRESCENT, seed=5.0)
    _k, pt = _on(ring, 0.1)
    cases = [((pt[0] + 30.0, pt[1] + 30.0, 32.0, 3.0), "from this island's coast"),
             ((*pt, SK.EDIT_WIDTH[0] - 1.0, 3.0), "wide is outside"),
             ((*pt, SK.EDIT_WIDTH[1] + 1.0, 3.0), "wide is outside"),
             ((*pt, 32.0, SK.EDIT_DEPTH[1] + 1.0), "outside what an edit can make"),
             ((*pt, 32.0, SK.EDIT_DEPTH[0] - 1.0), "outside what an edit can make"),
             ((*pt, 32.0, 0.2), "too small to see")]
    for edit, words in cases:
        with pytest.raises(SK.CoastEditRefused, match=words) as e:
            SK.coast_edit(ring, edit)
        assert e.value.where and e.value.gate == "coast-edit"
        assert "THE " not in str(e.value) and "LAW" not in str(e.value)   # plain words: no law names


def test_an_edit_that_breaks_a_cheap_law_is_refused_where_it_breaks():
    bar = [(650.0 + 50.0 * math.cos(2 * math.pi * k / 120), -595.0 + 7.0 * math.sin(2 * math.pi * k / 120))
           for k in range(120)]                          # a bar 14u thick
    k = min(range(len(bar)), key=lambda i: math.dist(bar[i], (650.0, -602.0)))
    with pytest.raises(SK.CoastEditRefused, match="too close together") as e:
        SK.coast_edit(bar, (*bar[k], 40.0, -10.0))      # pulling the near side in to 4u of the far one
    assert e.value.where and all(abs(x - 650.0) < 20.0 for x, _z in e.value.where)
    # on a rolled blob a finding the unedited ring already had is not the edit's: only new ones refuse
    ring, radii, c = _ring()
    before = SK._findings(ring, radii=radii, center=c)
    assert not any(before[law] for law in ("cross", "neck", "tip", "steep"))


def test_an_edit_may_not_take_the_ground_the_island_is_centred_on():
    """The sweep's crescent pulls: its bay pulled in over the island's centre, which the mint's placement probe then
    refused as a block failing the ground query. The ring law says it in words, at the centre."""
    ring = SK.dress(CRESCENT, seed=5.0)
    c = SK.centre(ring)
    _k, pt = _on(ring, 0.75)
    assert math.dist(pt, c) < 12.0                       # the bay's back, beside the centre
    with pytest.raises(SK.CoastEditRefused, match="centred on") as e:
        SK.coast_edit(ring, (*pt, 64.0, -8.0), center=c)
    assert e.value.where == [tuple(c)]
    SK.coast_edit(ring, (*pt, 64.0, 2.0), center=c)      # pushing the same stretch out is lawful


def test_edits_apply_in_order_each_on_the_ring_before_it():
    ring = SK.dress(HOOK, seed=9.0)
    _ka, a = _on(ring, 0.15)
    _kb, b = _on(ring, 0.6)
    one = SK.apply_coast_edits(ring, [(*a, 32.0, 3.0)])
    both = SK.apply_coast_edits(ring, [(*a, 32.0, 3.0), (*b, 48.0, -4.0)])
    then = SK.coast_edit(one["ring"], (*b, 48.0, -4.0), index=2)
    assert both["ring"] == then["ring"]
    assert both["moved"] == set(one["moved"]) | set(then["moved"]) and len(both["edits"]) == 2
    assert both["crest"] is None                         # a drawn coast: the mint insets its own crest


def test_a_blob_keeps_its_radial_crest_wherever_no_edit_reached():
    ring, radii, c = _ring()
    _k, pt = _on(ring, 0.3)
    ed = SK.apply_coast_edits(ring, [(*pt, 40.0, 5.0)], radii=radii, center=c)
    assert set(ed["crest"]) == ed["moved"]               # a crest of its own only where an edit reached
    built = I.build_landmass(**BLOB, n_patches=0)
    for i, (x, z) in enumerate(SK.blob_crest(ring, radii, c, [0.0] * len(ring))):
        assert (I._lat_snap(x), I._lat_snap(z)) == built["rim"][i]   # the mint's own floats


def test_parse_and_fmt_are_each_other_s_inverse():
    assert SK.parse_coast_edit("800.5,-640:40:-6.5") == (800.5, -640.0, 40.0, -6.5)
    assert SK.fmt_coast_edit((800.5, -640.0, 40.0, -6.5)) == "800.5,-640:40:-6.5"
    for bad in ("800,-640:40", "800:-640:40:6", "a,b:c:d", "800,-640:40:nan"):
        with pytest.raises(ValueError, match="X,Z:WIDTH:DEPTH|finite"):
            SK.parse_coast_edit(bad)


# ---------------------------------------------------------------- the pins
@same_libm
@pytest.mark.parametrize("name", sorted(CELL_LIP_DIGESTS))
def test_no_edit_is_the_old_mint_byte_for_byte(name):
    kw = BLOB_MINTS[name][0]
    for none in (None, []):
        assert mint_digest(I.build_landmass(**kw, coast_edits=none)) == CELL_LIP_DIGESTS[name]


def test_the_pins_alone_rebuild_the_unedited_island_exactly(monkeypatch):
    """An edit that moves nothing is the unedited mint, float for float and in order: the four pins hold all of it."""
    real = SK.apply_coast_edits

    def still(ring, edits, **kw):
        out = real(ring, edits, **kw)
        r0 = [tuple(map(float, p)) for p in ring]
        return {**out, "ring": r0, "radii": None if kw.get("radii") is None else list(kw["radii"]), "moved": set(),
                "crest": {} if kw.get("radii") is not None else None}
    monkeypatch.setattr(SK, "apply_coast_edits", still)
    for kw in (dict(BLOB), dict(center=(672.0, -608.0), outline=SK.dress(CRESCENT, seed=5.0), seed=5.0)):
        base = I.build_landmass(**kw, stamps=STAMPS)
        ring = base["outline"]
        _k, pt = _on([tuple(p) for p in ring], 0.4)
        same = I.build_landmass(**kw, stamps=STAMPS, coast_edits=[(*pt, 32.0, 3.0)])
        assert sorted(base["blocks"]) == sorted(same["blocks"])
        assert all(_block_equal(base["blocks"][b], same["blocks"][b]) for b in base["blocks"])
        assert same["placements"] == base["placements"] and same["mains_field"] == base["mains_field"]


def _far_changes(base, ed, far=12.0):
    """(tris more than ``far`` from every moved coast point whose corners or texture changed, blocks that differ)."""
    o0, o1 = base["outline"], ed["outline"]
    moved = [p for k in range(len(o0)) if tuple(o0[k]) != tuple(o1[k]) for p in (tuple(o0[k]), tuple(o1[k]))]

    def keys(b):
        pos, meta = b["world"]["pos"], b["world"]["meta"]
        out = collections.Counter()
        cents = {}
        for t, (blk, idall, fam, uvv) in zip(b["world"]["tris"], meta):
            key = (blk,) + tuple(sorted(tuple(pos[v]) + tuple(uv) for v, uv in zip(t, uvv))) + (fam,)
            out[key] += 1
            cents[key] = (sum(pos[v][0] for v in t) / 3.0, sum(pos[v][2] for v in t) / 3.0)
        return out, cents
    k0, c0 = keys(base)
    k1, c1 = keys(ed)
    n = 0
    for keyset, other, cents in ((k1, k0, c1), (k0, k1, c0)):
        for key in keyset:
            if key not in other:
                x, z = cents[key]
                if min(math.hypot(x - a, z - b) for a, b in moved) > far:
                    n += 1
    blocks = sorted(b for b in set(base["blocks"]) | set(ed["blocks"])
                    if b not in base["blocks"] or b not in ed["blocks"]
                    or not _block_equal(base["blocks"][b], ed["blocks"][b]))
    return n, blocks


@pytest.mark.parametrize("kind", ["blob", "drawn"])
def test_an_edit_changes_nothing_far_from_its_stretch(kind):
    if kind == "blob":
        kw = dict(BLOB)
    else:
        ring = SK.dress(HOOK, seed=9.0)
        kw = dict(center=SK.centre(ring), outline=ring, seed=9.0)
    base = I.build_landmass(**kw, stamps=STAMPS)
    for frac, w, d in ((0.1, 32.0, 4.0), (0.45, 40.0, -4.0), (0.75, 64.0, 6.0)):
        _k, pt = _on([tuple(p) for p in base["outline"]], frac)
        ed = I.build_landmass(**kw, stamps=STAMPS, coast_edits=[(*pt, w, d)])
        assert not ed["coast_edit"]["stamps_dropped"]
        n, blocks = _far_changes(base, ed)
        assert n == 0, (frac, w, d, n)
        # every block the stretch does not reach is the unedited block, byte for byte (order included)
        o0, o1 = base["outline"], ed["outline"]
        moved = [tuple(o0[k]) for k in range(len(o0)) if tuple(o0[k]) != tuple(o1[k])]
        for bx, by in blocks:
            x0, z1 = 64.0 * bx, -64.0 * by
            near = min(math.hypot(max(x0 - x, 0.0, x - x0 - 64.0), max(z1 - 64.0 - z, 0.0, z - z1)) for x, z in moved)
            assert near <= 12.0 + abs(d), ((bx, by), near)
        assert I.verify_landmass(ed)["clean"]


@pytest.mark.parametrize("pin", ["arc", "mains", "order", "stamps"])
def test_each_pin_is_what_keeps_the_far_side(monkeypatch, pin):
    """THE BREAK: each pin switched off on its own -- the far side (or an unreached block's bytes) must then move."""
    base = I.build_landmass(**BLOB, stamps=STAMPS)
    _k, pt = _on([tuple(p) for p in base["outline"]], 0.6)
    edits = [(*pt, 40.0, 5.0)]
    ok = I.build_landmass(**BLOB, stamps=STAMPS, coast_edits=edits)
    n_ok, blocks_ok = _far_changes(base, ok)
    assert n_ok == 0
    if pin == "arc":                                   # the wall's arc length from the edited ring's own start
        real_arc = I._arc_override
        monkeypatch.setattr(I, "_arc_override", lambda ring, cum, perim, moved: (
            [0.0] + [sum(math.dist(ring[i], ring[i + 1]) for i in range(k)) for k in range(1, len(ring))],
            real_arc(ring, cum, perim, moved)[1]))
    elif pin == "mains":
        monkeypatch.setattr(G, "assign_mains_pinned", lambda cells, pq, po, pre_quad=None, pre_ori=None, seed=0:
                            G.assign_mains_seeded(cells, pre_quad or {}, pre_ori or {}, seed=seed))
    elif pin == "order":
        monkeypatch.setattr(I, "_keep_order", lambda by_block, old: by_block)
    else:
        monkeypatch.setattr(G, "keep_stamps", lambda pls, cells, box_ok: G.place_stamps(
            cells, STAMPS, box_ok=box_ok, seed=0x1234) + ([],))
    bad = I.build_landmass(**BLOB, stamps=STAMPS, coast_edits=edits)
    n_bad, blocks_bad = _far_changes(base, bad)
    if pin == "order":                                   # the same triangles, other bytes in unreached blocks
        assert n_bad == 0 and len(blocks_bad) > len(blocks_ok)
    else:
        assert n_bad > 0


def test_a_decal_whose_ground_the_edit_takes_is_dropped_and_said():
    base = I.build_landmass(**BLOB, stamps=STAMPS)
    assert base["placements"]
    oi, oj, wc, hc = base["placements"][0][:4]
    bx, bz = 4.0 * (oi + wc / 2.0), 4.0 * (oj + hc / 2.0)   # the decal's middle: pull the nearest coast in over it
    ring = [tuple(p) for p in base["outline"]]
    k = min(range(len(ring)), key=lambda i: math.dist(ring[i], (bx, bz)))
    gone = None
    for depth in (-6.0, -8.0, -10.0):
        try:
            ed = I.build_landmass(**BLOB, stamps=STAMPS, coast_edits=[(*ring[k], 60.0, depth)])
        except SK.CoastEditRefused:
            continue
        if ed["coast_edit"]["stamps_dropped"]:
            gone = ed
            break
    assert gone is not None, "no pull took the decal's ground"
    d = gone["coast_edit"]["stamps_dropped"][0]
    assert d["cells"] == [wc, hc] and d["at"] == [round(bx, 2), round(bz, 2)]
    assert len(gone["placements"]) == len(base["placements"]) - len(gone["coast_edit"]["stamps_dropped"])
    assert all(p in base["placements"] for p in gone["placements"])   # what is left is what was there


def test_the_arc_pin_keeps_every_unmoved_point_and_runs_on_through_a_stretch():
    ring = [(math.cos(2 * math.pi * k / 40) * 20.0, math.sin(2 * math.pi * k / 40) * 20.0) for k in range(40)]
    cum = [0.0]
    for k in range(1, 40):
        cum.append(cum[-1] + math.dist(ring[k - 1], ring[k]))
    perim = cum[-1] + math.dist(ring[-1], ring[0])
    moved = {38, 39, 0, 1, 2}                            # a stretch across the ring's start
    out = list(ring)
    for k in moved:
        out[k] = (ring[k][0] * 1.2, ring[k][1] * 1.2)
    arc, stretch = I._arc_override(out, cum, perim, moved)
    assert all(arc[k] == cum[k] for k in range(40) if k not in moved)
    # walked forward from the stretch's first unmoved end, across the ring's start: rising, and the ends kept
    unwrapped = [arc[k] for k in (37, 38, 39)] + [arc[k] + perim for k in (0, 1, 2, 3)]
    assert unwrapped == sorted(unwrapped) and len(set(unwrapped)) == 7
    assert unwrapped[0] == cum[37] and unwrapped[-1] == cum[3] + perim
    assert len(stretch) == 1 and stretch[0] < 1.0      # pushed out: longer, so fewer texels a unit
    with pytest.raises(ValueError, match="every point"):
        I._arc_override(out, cum, perim, set(range(40)))


def test_the_order_pin_puts_shared_triangles_in_the_old_order():
    a, b, c, d = (("a",), 1.0, "x"), (("b",), 1.0, "x"), (("c",), 1.0, "x"), (("d",), 1.0, "x")
    old = {(0, 0): [a, b, c], (1, 0): [a]}
    new = {(0, 0): [d, c, a, b], (1, 0): [b, a], (2, 0): [c]}
    out = I._keep_order(new, old)
    assert out[(0, 0)] == [a, b, c, d] and out[(1, 0)] == [a, b] and out[(2, 0)] == [c]


def test_what_an_edit_does_not_apply_to_is_refused():
    with pytest.raises(ValueError, match="beach"):
        I.build_landmass(center=(672.0, -608.0), base_radius=18.0, seed=9.0, beach={"bearing": (110.0, 160.0)},
                         coast_edits=[(690.0, -608.0, 24.0, 2.0)])
    with pytest.raises(ValueError, match="prefab frame"):
        I.build_landmass(**BLOB, prefab_frame=True, coast_edits=[(840.0, -672.0, 24.0, 2.0)])
    with pytest.raises(ValueError, match="cell-clipped lip"):
        I.build_landmass(**BLOB, cell_lip=False, coast_edits=[(840.0, -672.0, 24.0, 2.0)])


# ---------------------------------------------------------------- the recipe key and the command
def test_the_row_carries_the_edits_and_a_row_without_them_is_untouched():
    pts = SK.snapped(HOOK)
    edits = [(650.5, -600.0, 32.0, 4.0), (700.0, -570.5, 48.0, -3.5)]
    argv = IE.command("M", None, seed=9, sketch=pts, dry_run=False, coast_edits=edits)
    assert argv[-2:] == ["--coast-edit=650.5,-600:32:4", "--coast-edit=700,-570.5:48:-3.5"]
    assert IE.command("M", None, seed=9, sketch=pts, dry_run=False) == argv[:-2]   # no edits: the old command
    row = RC.row_for(argv)
    assert row["coast_edits"] == [list(e) for e in edits]
    old = RC.row_for(argv[:-2])
    assert "coast_edits" not in old and RC.canon(old) == old
    assert RC.canon({**old, "coast_edits": []}) == old  # an empty list is no edit
    blob = RC.row_for(IE.command("M", (800.0, -672.0), seed=5, radius=40.0, dry_run=False,
                                 coast_edits=[(841.0, -672.0, 30.0, 2.5)]))
    assert blob["coast_edits"] == [[841.0, -672.0, 30.0, 2.5]] and blob["center"] == [800.0, -672.0]
    assert RC.label(row).endswith(", its coast shaped in 2 places")
    assert RC.label(old) == RC.label(row).removesuffix(", its coast shaped in 2 places")
    text = RC.dumps([row, old])
    assert "coast_edits = [[650.5, -600.0, 32.0, 4.0], [700.0, -570.5, 48.0, -3.5]]" in text
    back = RC.loads(text)
    assert back == [row, old]
    with pytest.raises(ValueError, match="prefab frame"):
        RC.row_for(IE.command("M", (800.0, -672.0), seed=5, dry_run=False, coast_edits=[(841.0, -672.0, 30.0, 2.5)])
                   + ["--prefab-frame"])


def test_the_window_covers_where_an_edit_pushed_the_coast():
    row = {"table": "island", "center": [800.0, -672.0], "radius": 40.0, "seed": 5.0}
    ring = [tuple(p) for p in IE.outline((800.0, -672.0), radius=40.0, seed=5.0)]
    k = max(range(len(ring)), key=lambda i: ring[i][0])  # the east coast: push it out
    edited = {**row, "coast_edits": [[*ring[k], 60.0, 10.0]]}
    ring2 = IE.outline((800.0, -672.0), radius=40.0, seed=5.0, coast_edits=edited["coast_edits"])
    assert max(p[0] for p in ring2) > max(p[0] for p in ring) + 9.0
    step = {"row": edited, "cells": []}
    assert {(bx % 24, by) for bx, by in IE.footprint(ring2)} <= RC.replay_window(step)
    assert RC.replay_window({"row": row, "cells": []}) <= RC.replay_window(step)
    assert IE.coast_laws((800.0, -672.0), radius=40.0, seed=5.0, coast_edits=edited["coast_edits"])["ok"]
    bad = IE.coast_laws((800.0, -672.0), radius=40.0, seed=5.0, coast_edits=[[900.0, -672.0, 30.0, 3.0]])
    assert not bad["ok"] and "from this island's coast" in bad["why"] and bad["where"]


def test_the_window_judges_a_row_s_edits_with_its_own_wall_run(monkeypatch):
    """A world-fuse row may carry rim_run: the edit's laws (a blob's steep wall) read it, so the window's edited ring
    must be the one the mint will judge -- a law refusing it at the default run would leave the window the unedited
    island's alone."""
    seen = []
    real = SK.apply_coast_edits

    def spy(ring, edits, **kw):
        seen.append(kw.get("rim_run"))
        return real(ring, edits, **kw)
    monkeypatch.setattr(SK, "apply_coast_edits", spy)
    row = {"table": "island", "center": [800.0, -672.0], "radius": 40.0, "seed": 5.0, "rim_run": 1.6,
           "coast_edits": [[841.0, -672.0, 30.0, 2.5]]}
    RC.replay_window({"row": row, "cells": []})
    assert seen == [1.6]


def _hermetic(monkeypatch):
    monkeypatch.setattr(I, "_real_block_parts", lambda blk, **k: {})
    monkeypatch.setattr(M, "mod_overwrite_gate", lambda *a, **k: None)
    monkeypatch.setattr(I, "_sea_plane", lambda disc, game: None)
    monkeypatch.setattr(G, "extract_stamps", lambda disc=1, **k: STAMPS)


def test_a_row_with_edits_mints_the_command_s_own_bytes(monkeypatch, tmp_path):
    """The card's command (the CLI) and the recipe row (world-fuse) reach the same mint: the very same meshes."""
    _hermetic(monkeypatch)
    built = []
    real = I.build_landmass

    def capture(**kw):
        b = real(**kw)
        if b is not None and not kw.get("_pins_out") and not kw.get("_edit"):
            built.append(b)
        return b
    monkeypatch.setattr(I, "build_landmass", capture)
    ring = SK.dress(SK.snapped(HOOK), seed=9.0)
    _k, pt = _on(ring, 0.3)
    argv = IE.command("Src", None, seed=9, sketch=SK.snapped(HOOK), dry_run=True,
                      coast_edits=[(round(pt[0], 1), round(pt[1], 1), 40.0, 4.0)])
    (tmp_path / "StreamingAssets").mkdir()
    assert cli.main(["--game", str(tmp_path)] + argv) == 0
    by_cli = built[-1]
    row = RC.row_for([a for a in argv if a != "--dry-run"])
    res = FU.compose_layout("Src", {"island": [{k: v for k, v in row.items() if k != "table"}]}, game=tmp_path,
                            dry_run=True)
    assert res["clean"], res["gates"]
    by_row = built[-1]
    assert by_row is not by_cli and "coast_edit" in by_row
    assert sorted(by_cli["blocks"]) == sorted(by_row["blocks"])
    assert all(_block_equal(by_cli["blocks"][b], by_row["blocks"][b]) for b in by_cli["blocks"])


def test_the_cli_reads_coast_edits_in_order_and_reports_what_they_did(monkeypatch, tmp_path):
    calls = []

    def landmass(mod, **kw):
        calls.append(kw)
        out = {"op": "landmass", "center": [800.0, -672.0], "seed": kw["seed"], "radius": 40.0,
               "blocks": [{"block": [12, 10], "verts": 3, "tris": 1}], "report": {"clean": True}, "area": None}
        if kw.get("coast_edits"):
            out["coast_edits"] = [list(e) for e in kw["coast_edits"]]
            out["coast_edit"] = {"edits": [{"at": [841.0, -672.0], "width": 30.0, "depth": 2.5,
                                            "picked": [841.9, -672.0], "points": 11, "most": 2.5}], "moved": 11,
                                 "stretch": [0.95], "stamps_kept": 1,
                                 "stamps_dropped": [{"at": [820.0, -660.0], "cells": [5, 5],
                                                     "box": [810.0, -670.0, 830.0, -650.0]}], "pin_s": 0.1}
        return out
    monkeypatch.setattr(I, "landmass", landmass)
    rep = tmp_path / "v.json"
    head = ["--game", str(tmp_path), "world-island", "--mod-folder", "M", "--center", "800,-672", "--radius", "40",
            "--seed", "5", "--dry-run", "--report-json", str(rep)]
    argv = head + ["--coast-edit", "841,-672:30:2.5", "--coast-edit=760,-680:40:-3"]
    assert cli.main(argv) == 0
    assert calls[-1]["coast_edits"] == [(841.0, -672.0, 30.0, 2.5), (760.0, -680.0, 40.0, -3.0)]
    v = json.loads(rep.read_text())
    assert v["ok"] and v["coast_edit"]["stamps_dropped"][0]["at"] == [820.0, -660.0]
    assert v["coast_edits"] == [[841.0, -672.0, 30.0, 2.5], [760.0, -680.0, 40.0, -3.0]]
    assert cli.main(head) == 0                           # without the flag: no coast_edits argument at all
    assert "coast_edits" not in calls[-1]
    assert cli.main(head + ["--coast-edit", "841,-672:30"]) == 2
    v = json.loads(rep.read_text())
    assert not v["ok"] and "X,Z:WIDTH:DEPTH" in v["refused"]["message"]

    def refuse(mod, **kw):
        raise SK.CoastEditRefused("coast edit 1 at 900.0, -672.0: the point is 51u from this island's coast",
                                  [(900.0, -672.0)])
    monkeypatch.setattr(I, "landmass", refuse)
    assert cli.main(argv) == 2
    v = json.loads(rep.read_text())
    assert v["refused"]["gate"] == "coast-edit" and v["refused"]["where"] == [[900.0, -672.0]]


def test_the_card_says_an_edited_island_takes_longer():
    """An edit builds the island without its edits first (the pins): measured up to 1.7 times the job."""
    for n in (1, 12, 57, 172):
        assert IE.mint_seconds(n, edited=True) == pytest.approx(IE.mint_seconds(n) * IE.EDIT_FACTOR)
        assert IE.mint_seconds(n) == IE.mint_seconds(n, edited=False)
    assert IE.mint_time(120, edited=True) != IE.mint_time(120)   # a 900u C: about 40 s, not about 20
    assert IE.mint_time(120) == "about 20 seconds" and IE.mint_time(120, edited=True) == "about 40 seconds"


def test_the_mint_refuses_an_edit_through_the_real_call(monkeypatch, tmp_path):
    _hermetic(monkeypatch)
    with pytest.raises(SK.CoastEditRefused, match="from this island's coast"):
        I.landmass("modx", **BLOB, game=tmp_path, dry_run=True, coast_edits=[(900.0, -672.0, 30.0, 3.0)])
    ring, _r, _c = _ring()
    _k, pt = _on(ring, 0.25)
    s = I.landmass("modx", **BLOB, game=tmp_path, dry_run=True, coast_edits=[(*pt, 32.0, 3.0)])
    assert s["report"]["clean"] and s["coast_edits"] == [[*pt, 32.0, 3.0]]
    assert s["coast_edit"]["edits"][0]["points"] > 0 and "stamps_dropped" in s["coast_edit"]
    plain = I.landmass("modx", **BLOB, game=tmp_path, dry_run=True)
    assert "coast_edit" not in plain and "coast_edits" not in plain


# ---------------------------------------------------------------- the review's findings, each fenced
R24 = dict(center=(400.0, -400.0), base_radius=24.0, seed=3.0)
#: two edits on the r24 blob whose stretches leave ONE of its 96 coast points where it was
ONE_LEFT = [(424.1, -399.8, 90.0, 2.0), (382.0, -409.9, 103.1, 2.0)]


def test_an_edit_that_leaves_one_coast_point_mints_and_one_that_leaves_none_is_refused_in_words():
    """The arc pin walked a stretch from its unmoved end to the next; with ONE point unmoved that walk stopped at once
    and divided by a zero length (ZeroDivisionError, past every refusal the CLI catches: a traceback, no report)."""
    ring, radii, c = _ring(R24)
    ed = SK.apply_coast_edits(ring, ONE_LEFT, radii=radii, center=c)
    assert len(ed["moved"]) == len(ring) - 1
    built = I.build_landmass(**R24, stamps=None, coast_edits=ONE_LEFT)
    assert built["coast_edit"]["moved"] == len(ring) - 1
    (kept,) = [k for k in range(len(ring)) if tuple(built["outline"][k]) == ring[k]]
    # the arc pin itself: the one unmoved point keeps its arc, the rest re-spaced once round from it
    pins = {}
    I.build_landmass(**R24, stamps=None, _pins_out=pins)
    arc, stretch = I._arc_override(ed["ring"], pins["cum"], pins["perim"], ed["moved"])
    assert arc[kept] == pins["cum"][kept] and len(stretch) == 1
    unwrapped = [arc[(kept + s) % len(ring)] + (pins["perim"] if (kept + s) % len(ring) < kept else 0.0)
                 for s in range(len(ring))]
    assert unwrapped == sorted(unwrapped) and unwrapped[-1] < arc[kept] + pins["perim"]
    with pytest.raises(SK.CoastEditRefused, match="all round this island's coast.*leave some of it as it was"):
        SK.apply_coast_edits(ring, [ONE_LEFT[0], (382.0, -409.9, 108.0, 2.0)], radii=radii, center=c)


def test_a_blob_s_edited_crest_stands_its_own_wall_run_in():
    """A blob minted with another wall run (--rim-run) kept it everywhere but the edited stretch, whose crest stood
    the default 1u in: a step in the cliff top at both ends of the stretch that every gate passed."""
    for rim_run in (2.0, 1.6):
        kw = dict(BLOB, rim_run=rim_run)
        base = I.build_landmass(**kw, stamps=None)
        ring = [tuple(p) for p in base["outline"]]
        _k, pt = _on(ring, 0.1)
        ed = I.build_landmass(**kw, stamps=None, coast_edits=[(*pt, 32.0, 4.0)])
        o1, rim = ed["outline"], ed["rim"]
        moved = [k for k in range(len(ring)) if tuple(o1[k]) != ring[k]]
        inset = [math.dist(o1[k], rim[k]) for k in moved]
        # (the cell-clipped lip snaps a crest onto a lattice line it nearly sits on: up to LATTICE_SNAP each way)
        assert moved and all(abs(d - rim_run) <= math.sqrt(2.0) * I.LATTICE_SNAP + 1e-6 for d in inset), \
            (rim_run, min(inset), max(inset))


def test_a_coast_edit_on_an_island_with_rolling_relief_is_refused_in_words():
    """Relief eases to the cliff top over 12u, so moving the crest moves the ground's height 12u in, and the smoothed
    normals a triangle further: ~20u, and blocks the edit never reached, changed (the review's measurement)."""
    ring, _r, _c = _ring()
    _k, pt = _on(ring, 0.3)
    with pytest.raises(ValueError, match="only on a flat island.*without the relief"):
        I.build_landmass(**BLOB, stamps=None, relief_amp=1.3, coast_edits=[(*pt, 32.0, 3.0)])
    I.build_landmass(**BLOB, stamps=None, relief_amp=0.0, coast_edits=[(*pt, 32.0, 3.0)])     # flat: as before


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_a_row_s_non_finite_number_is_refused_as_the_command_refuses_it(bad):
    """TOML reads nan and inf as numbers, and a recipe row reaches the mint without the CLI's parse."""
    ring, radii, c = _ring()
    for edit in ((bad, -652.3, 32.0, 4.0), (830.0, bad, 32.0, 4.0), (830.0, -652.3, bad, 4.0),
                 (830.0, -652.3, 32.0, bad)):
        with pytest.raises(SK.CoastEditRefused, match="numbers must be finite") as e:
            SK.apply_coast_edits(ring, [edit], radii=radii, center=c)
        assert "infu" not in str(e.value) and "nanu" not in str(e.value)


def test_the_new_cells_of_one_edit_draw_their_tiles_whatever_another_edit_adds():
    """THE MAINS PIN's new cells each draw from their own stream: two groups of new cells far apart -- the first's
    tiles are the same with or without the second (one stream re-rolled them whenever the second sorted first)."""
    pin = {(i, j): ((i + j) % 2, j % 2) for i in range(20) for j in range(20) if 2 < i < 17 and 2 < j < 17}
    ori = {c: 90 for c in pin}
    a = [(18, j) for j in range(5, 9)] + [(19, 6)]
    b = [(1, j) for j in range(10, 14)] + [(0, 11)]          # sorts before a
    qa, oa = G.assign_mains_pinned(list(pin) + a, pin, ori, seed=7)
    qab, oab = G.assign_mains_pinned(list(pin) + a + b, pin, ori, seed=7)
    assert all(qa[c] == qab[c] and oa[c] == oab[c] for c in a)
    assert all(qab[c] == pin[c] for c in pin)
    # (assign_mains_seeded's single stream, the old lip path, is unchanged: per_cell is off by default)
    assert G.assign_mains_seeded(a, {}, {}, seed=7) == G.assign_mains(a, seed=7)


def test_the_order_pin_sorts_what_the_unedited_island_lacked():
    a, b, c, d = (("a",), 1.0, "x"), (("b",), 1.0, "x"), (("c",), 1.0, "x"), (("d",), 1.0, "x")
    old = {(0, 0): [b, a]}
    for new in ([d, c, a, b], [c, b, d, a], [a, d, b, c]):
        out = I._keep_order({(0, 0): new, (1, 0): list(reversed(new))}, old)
        assert out[(0, 0)] == [b, a, c, d] and out[(1, 0)] == [a, b, c, d]


@pytest.mark.parametrize("kind", ["blob", "drawn"])
def test_adding_an_edit_changes_nothing_far_from_it(kind):
    """THE REVIEW'S INCREMENTAL CASE: the island with edit A, then with A and B, B far from A. Each was local against
    the UNEDITED island, but adding B re-tiled and re-normaled A's stretch, far from B (blocks only A reached got
    other bytes): the new cells' tiles came from one stream, and the order pin left new triangles in the ring's own
    numbering. Now [A] -> [A, B] changes nothing more than 12u from B, and every block B does not reach is byte for
    byte [A]'s."""
    if kind == "blob":
        kw = dict(BLOB)
    else:
        ring = SK.dress(HOOK, seed=9.0)
        kw = dict(center=SK.centre(ring), outline=ring, seed=9.0)
    base = I.build_landmass(**kw, stamps=STAMPS)
    ring = [tuple(p) for p in base["outline"]]
    for fa, fb in ((0.1, 0.6), (0.6, 0.1)):
        _k, pa = _on(ring, fa)
        _k, pb = _on(ring, fb)
        one = I.build_landmass(**kw, stamps=STAMPS, coast_edits=[(*pa, 48.0, 6.0)])
        two = I.build_landmass(**kw, stamps=STAMPS, coast_edits=[(*pa, 48.0, 6.0), (*pb, 48.0, 6.0)])
        n, blocks = _far_changes(one, two)
        assert n == 0, (kind, fa, fb, n)
        o1, o2 = one["outline"], two["outline"]
        moved = [tuple(o1[k]) for k in range(len(o1)) if tuple(o1[k]) != tuple(o2[k])]
        assert moved
        for bx, by in blocks:
            x0, z1 = 64.0 * bx, -64.0 * by
            near = min(math.hypot(max(x0 - x, 0.0, x - x0 - 64.0), max(z1 - 64.0 - z, 0.0, z - z1)) for x, z in moved)
            assert near <= 12.0 + 6.0, (kind, (bx, by), near)


def test_the_old_abbreviations_of_the_landing_policy_still_name_it():
    """argparse takes any unique prefix of an option: before --coast-edit, --coast (and --co, --coa, --coas) meant
    --coastnav-policy alone, and the new option made them ambiguous (exit 2)."""
    p = cli.build_parser()
    head = ["world-island", "--mod-folder", "m", "--center", "800,-672", "--seed", "5"]
    for ab in ("--co", "--coa", "--coas", "--coast", "--coastn", "--coastnav-policy"):
        a = p.parse_args(head + [ab, "cliffs-refuse"])
        assert a.coastnav_policy == "cliffs-refuse" and a.coast_edit is None, ab
    assert p.parse_args(head + ["--coast=cliffs-refuse"]).coastnav_policy == "cliffs-refuse"
    assert p.parse_args(head).coastnav_policy == "land-anywhere"                      # its default, unchanged
    assert p.parse_args(head + ["--coast-edit=841,-672:30:2.5"]).coast_edit == ["841,-672:30:2.5"]
    assert p.parse_args(head + ["--coast-e", "841,-672:30:2.5"]).coast_edit == ["841,-672:30:2.5"]
    sub = next(a for a in p._actions if isinstance(a, __import__("argparse")._SubParsersAction))
    import re
    assert not re.search(r"--co(a|as|ast)?[\s\],]", sub.choices["world-island"].format_help())   # hidden from help


# ---------------------------------------------------------------- the second review's findings, each fenced
#: blobs that fit the map's top row and its bottom row with under 10u to spare
TOP = dict(center=(300.0, -36.0), base_radius=28.0, seed=5.0)
BOTTOM = dict(center=(300.0, -1244.0), base_radius=28.0, seed=5.0)


def _tip(kw, north):
    ring = [tuple(map(float, p)) for p in IE.outline(kw["center"], radius=kw["base_radius"], seed=kw["seed"])]
    return (max if north else min)(ring, key=lambda p: p[1])


@pytest.mark.parametrize("kw, north, row, edge", [(TOP, True, -1, "past its top edge (world z 0)"),
                                                  (BOTTOM, False, 20, "past its bottom edge (world z -1279)")])
def test_an_edit_that_takes_an_island_off_the_map_is_refused_as_the_edit_s(kw, north, row, edge):
    """An island that fits the map, pushed past its top or bottom row by a coast edit: the refusal names that edit (its
    point as given) and says to shape it less, not to move the island, and carries the coast-edit gate."""
    I.build_landmass(**kw)                               # it fits without its edits
    tip, far = _tip(kw, north), _tip(kw, not north)
    edits = [(far[0], far[1], 40.0, 2.0), (tip[0], tip[1], 40.0, 12.0)]
    with pytest.raises(SK.CoastEditRefused) as e:
        I.build_landmass(**kw, coast_edits=edits)
    msg = str(e.value)
    assert e.value.gate == "coast-edit"
    assert msg.startswith(f"coast edit 2 at {tip[0]:.1f}, {tip[1]:.1f} pushes the island off the map, {edge}")
    assert f"rows [{row}]" in msg and "Push that stretch out less" in msg
    assert "Shift center" not in msg and "coast edit 1" not in msg   # not the island's place, not the other edit
    assert e.value.where == [pytest.approx(tip, abs=1e-3)]   # marked where the edit picked the coast


def test_an_island_off_the_map_without_its_edits_keeps_the_gate_s_own_words():
    kw = dict(TOP, center=(300.0, -24.0))
    with pytest.raises(ValueError) as plain:
        I.build_landmass(**kw)
    far = _tip(kw, north=False)
    with pytest.raises(ValueError) as edited:
        I.build_landmass(**kw, coast_edits=[(far[0], far[1], 40.0, 2.0)])
    for e in (plain.value, edited.value):
        assert type(e) is ValueError and getattr(e, "gate", "error") == "error"   # the very refusal it was
        assert "spills OFF the 24x20 overworld block grid at rows [-1]" in str(e)
        assert str(e).endswith("Shift center=(300,-24) / base_radius=28.0 so every touched block is on the map.")


def test_a_refusal_names_an_edit_s_point_as_given_across_the_seam():
    """A point a world's width away names the same coast (the wrap), but the words say the x the user wrote."""
    kw = dict(center=(20.0, -1100.0), base_radius=40.0, seed=5.0)
    ring = [tuple(map(float, p)) for p in IE.outline(kw["center"], radius=kw["base_radius"], seed=kw["seed"])]
    west = min(ring, key=lambda p: p[0])
    assert west[0] < 0.0                                 # the coast crosses the seam
    given = (west[0] + 1536.0, west[1])
    words = f"coast edit 1 at {given[0]:.1f}, {given[1]:.1f}: a stretch 12u wide is outside"
    with pytest.raises(SK.CoastEditRefused) as e:
        SK.coast_edit(ring, (*given, 12.0, 6.0))
    assert str(e.value).startswith(words)
    assert e.value.where == [pytest.approx(west, abs=1e-6)]   # the mark stands on the coast, in its own frame
    with pytest.raises(SK.CoastEditRefused) as e:
        I.build_landmass(**kw, coast_edits=[(*given, 12.0, 6.0)])
    assert str(e.value).startswith(words)


def test_the_off_map_words_name_every_edit_whose_stretch_is_off_the_map_and_no_other():
    ring = [(0.0, 1.0), (5.0, -5.0), (10.0, 0.5), (5.0, -1281.0)]
    recs = [{"at": [float(x), float(z)], "picked": [float(x), float(z)], "depth": 4.0} for x, z in ring]
    ed = {"ring": ring, "edits": recs, "moved_by": [{0}, {1}, {2}]}
    e = I._off_map_refusal([-1], ed)
    assert str(e).startswith("coast edits 1 at 0.0, 1.0 and 3 at 10.0, 0.5 push the island off the map, past its "
                             "top edge (world z 0)") and "Push those stretches out less" in str(e)
    assert e.where == [(0.0, 1.0), (10.0, 0.5)] and e.gate == "coast-edit"
    e = I._off_map_refusal([-1, 20], dict(ed, moved_by=[{1}, {3}, set(), set()]))
    assert str(e).startswith("coast edit 2 at 5.0, -5.0 pushes the island off the map, past its top edge (world z 0) "
                             "and bottom edge (world z -1279)")
    e = I._off_map_refusal([-1], dict(ed, moved_by=[{1}]))   # the footprint spilled past the coast itself
    assert str(e).startswith("its coast edits push the island off the map") and "Push them out less" in str(e)
    assert e.where == [tuple(r["picked"]) for r in recs]


def test_the_off_map_words_never_name_a_pull_nor_a_point_on_the_edge():
    """The integrated review's nits: a pull that shares an off-map point with a push is not named (a pull takes no
    land off the map), and a point exactly on world z 0 is on the map, as _split_at_borders reads it."""
    ring = [(0.0, 1.0), (5.0, 0.0), (10.0, 0.5)]
    recs = [{"at": [x, z], "picked": [x, z], "depth": d} for (x, z), d in zip(ring, (12.0, 6.0, -3.0))]
    e = I._off_map_refusal([-1], {"ring": ring, "edits": recs, "moved_by": [{0}, {1}, {0, 2}]})
    assert str(e).startswith("coast edit 1 at 0.0, 1.0 pushes the island off the map"), str(e)
    assert e.where == [(0.0, 1.0)]
