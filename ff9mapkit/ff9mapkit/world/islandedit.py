"""A new island as the overworld editor drives it (rung C5): its coastline as the ghost (the mint's own outline call,
cheap and exact for a seed), the open-ocean and free-block laws as a preview, and the ONE place the editor's
``world-island`` command is built.

THE CLI STAYS THE ORACLE: Check runs :func:`command` with ``--dry-run`` and Accept without, and both read the verdict
``--report-json`` writes. The ghost is not a carve: :func:`outline` is the same pure call ``island.build_landmass``
makes for the coast ring (``mesh.blob_outline`` / ``multi_blob_outline``), so the ghost is the coast the mint will
build, before any job runs.

THE SEED is always explicit in the command: ``world-island`` derives one from the centre when none is given, so a
re-run elsewhere would not reproduce it, and the recipe row must.

THE LAWS the preview runs are ``island.landmass``' first two refusals: every block the island touches is TRUE open
ocean on the stock disc (a sea-only prefab has no Terrain transform to bind to), and no folder of the stack (nor the
draft) already overrides one (the mod-overwrite gate). The builder's geometry gates run on Check.

THE DISC-4 HALF needs nothing here: a mint's disc-4 step is the mirror's COPY (no replay), which a draft cannot run
and Promote runs in the live folder, as ``world-island`` itself would there.
"""
from __future__ import annotations

import math

import numpy as np

from .forestedit import CENTRE_STEP, SoupIndex, _pip, fmt_num, read_verdict   # noqa: F401  (the tools' shared kit)

RADIUS_RANGE = (12.0, 96.0)       # the radius handle's stops (the mint densifies its ring past 60)
LOBES_RANGE = (1, 3)
HEIGHT_RANGE = (2.0, 6.0)
SEED_MAX = 996                     # the centre-derived seed's own range (int(...) % 997)
DEFAULTS = {"radius": 24.0, "lobes": 1, "height": 3.2, "ground": "grass"}
#: (blocks, seconds) of a ``world-island`` check job, measured as the card runs it (editor rung C36, ``perf/
#: mint_times.py``: a fresh ``python -m ff9mapkit`` with its bytecode warm, in a fresh blank-world draft): a rolled
#: island of radius 24 and 72, a lumpy drawn C 200, 380, 600 and 900u across, and a drawn octagon 800u across (the
#: most blocks a coast under the span cap covers). The time grows with the land. (C35's table, before the sea cut and
#: the coast-nav stamp were made fast, ran to 89 s at 120 blocks; C36 measured 49 s before and 21 s after.)
MINT_SECONDS = ((1, 2.2), (9, 2.5), (12, 2.9), (27, 7.0), (57, 10.0), (120, 20.7), (172, 34.3))
#: an Accept runs the same mint and writes every file: 1.33 to 1.47 times its check from 9 blocks up (C36; C35's
#: slower stamp made it 2)
ACCEPT_FACTOR = 1.5
#: an island with coast edits (rung C38) is built once without them first, to keep the rest of it as it was: its
#: job takes up to this many times the same island's without them (perf/coast_edit_identity.py timing, the card's
#: own jobs in a fresh blank-world draft, one +4u edit: a check 1.43 to 1.70 times, an Accept 1.05 to 1.69, over
#: drawn coasts of 12 to 172 blocks -- e.g. a 900u C checks in 39 s, was 23)
EDIT_FACTOR = 1.7


def mint_seconds(blocks: int, *, edited: bool = False) -> float:
    """About how long a ``world-island`` job over ``blocks`` blocks takes: the measured points joined straight, the
    last stretch's slope carried on past them (never less than the smallest). ``edited``: with coast edits."""
    pts = MINT_SECONDS
    k = EDIT_FACTOR if edited else 1.0
    if blocks <= pts[0][0]:
        return pts[0][1] * k
    for (b0, s0), (b1, s1) in zip(pts, pts[1:]):
        if blocks <= b1:
            return (s0 + (s1 - s0) * (blocks - b0) / (b1 - b0)) * k
    (b0, s0), (b1, s1) = pts[-2], pts[-1]
    return (s1 + (s1 - s0) * (blocks - b1) / (b1 - b0)) * k


def mint_time(blocks: int, kind: str = "check", *, edited: bool = False) -> str:
    """:func:`mint_seconds` in the island card's words: a check's, or an Accept's (``kind="accept"``); ``edited``:
    an island with coast edits."""
    s = mint_seconds(blocks, edited=edited) * (ACCEPT_FACTOR if kind == "accept" else 1.0)
    if s < 15:
        return "a few seconds"
    if s < 55:
        return f"about {int(round(s / 10.0)) * 10} seconds"
    if s < 75:
        return "about a minute"
    if s < 105:
        return "about a minute and a half"
    whole, half = divmod(int(round(s / 30.0)), 2)
    return f"about {whole}{' and a half' if half else ''} minutes"


def grounds() -> list:
    """The ground families an island can be minted in: those whose cliff wall stock dresses as a SEA cliff (THE
    WALL-CONTEXT LAW refuses the rest at the mint)."""
    from .grassland import GROUNDS
    return [name for name, g in GROUNDS.items() if g.get("cls") == "island" and g.get("wall_coastal")]


def outline(center, *, radius: float = 24.0, seed: float, lobes: int = 1, sketch=None, coast_edits=None,
            height: float = 3.2, rim_run: float = 1.0) -> np.ndarray:
    """The coast ring the mint builds, ``(n, 2)`` world ``(x, z)``: ``build_landmass``' own outline call. A
    ``sketch`` (corner points) is dressed by ``world.sketch.dress``, the call ``island.landmass`` makes for it; the
    centre, the radius and the lobes do not apply then. ``coast_edits`` (rung C38): the ring those edits leave
    (``sketch.apply_coast_edits``, the mint's own call: raises ``sketch.CoastEditRefused`` for an edit it refuses;
    ``height`` and ``rim_run`` are the island's, which a blob's steep-wall law reads)."""
    from . import mesh as M
    radii = None
    if sketch is not None:
        from . import sketch as SK
        pts = SK.dress(sketch, seed=seed)
    else:
        cx, cz = float(center[0]), float(center[1])
        if lobes >= 2:
            pts, radii = M.multi_blob_outline(cx, cz, lobes=lobes, base_radius=radius, seed=seed, undulation=0.11)
        else:
            pts, radii = M.blob_outline(cx, cz, base_radius=radius, seed=seed, undulation=0.11,
                                        n=max(96, int(math.ceil(radius * 1.6))), n_corners=3, corner_strength=0.26)
    if coast_edits:
        from . import sketch as SK
        c = SK.centre(pts) if sketch is not None else (float(center[0]), float(center[1]))
        pts = SK.apply_coast_edits(pts, [tuple(map(float, e)) for e in coast_edits], radii=radii, center=c,
                                   land_height=height, rim_run=rim_run)["ring"]
    return np.asarray(pts, dtype=np.float64)


def coast_laws(center, *, radius: float = 24.0, seed: float, lobes: int = 1, height: float = 3.2,
               sketch=None, coast_edits=None) -> dict:
    """The gates the mint runs on the COAST ALONE, before any block is read: ``{"ok", "why", "where"}``.

    * a drawn coast: ``sketch.check`` (it crosses itself, a neck too thin, a tip too sharp, the shape gate);
    * a rolled one: the shape gate (``verify_landmass``' bounds over ``mesh.outline_shape_stats``) and the steep
      wall (``island.steep_wall_points``: a deep corner dent stands the cliff near vertical, and the mint's walk
      filter gate refuses it -- about one rolled shape in fifteen);
    * ``coast_edits`` (rung C38), on either: the island's coast laws first, then each edit's own
      (``sketch.apply_coast_edits``: its point on this coast, its width and depth in range, and the laws above on
      what it changed).

    Both are the mint's own measurements, so a coast that fails here fails ``world-island`` the same way; the
    card shows it while you drag, and New shape rolls only seeds that pass."""
    if coast_edits:
        got = coast_laws(center, radius=radius, seed=seed, lobes=lobes, height=height, sketch=sketch)
        if not got["ok"]:
            return got
        from . import sketch as SK
        try:
            outline(center, radius=radius, seed=seed, lobes=lobes, sketch=sketch, coast_edits=coast_edits,
                    height=height)
        except SK.CoastEditRefused as e:
            return {"ok": False, "why": str(e), "where": list(e.where)}
        return {"ok": True, "why": "", "where": []}
    from . import island as I
    from . import mesh as M
    if sketch is not None:
        from . import sketch as SK
        try:
            ck = SK.check(SK.dress(sketch, seed=seed))
        except SK.SketchRefused as e:
            return {"ok": False, "why": str(e), "where": list(e.where)}
        return {"ok": ck["ok"], "why": ck["why"], "where": ck["where"]}
    cx, cz = float(center[0]), float(center[1])
    radii = I._blob_radii((cx, cz), radius, seed, lobes)
    ring = [tuple(p) for p in outline((cx, cz), radius=radius, seed=seed, lobes=lobes)]
    shape = M.outline_shape_stats(ring)
    if not (8.0 <= shape["med_turn"] <= 35.0 and shape["acute"] <= 0.12 and shape["max_turn"] < 150.0):
        why = I.refusal_reasons({"shape": {**shape, "ok": False}})[0]
        return {"ok": False, "why": why, "where": []}
    steep = I.steep_wall_points(ring, center=(cx, cz), radii=radii, land_height=height)
    if steep:
        return {"ok": False, "why": f"the cliff wall would stand too steep in {len(steep)} "
                                    f"place{'s' if len(steep) != 1 else ''} (a deep corner of this shape)",
                "where": steep[:24]}
    return {"ok": True, "why": "", "where": []}


def footprint(ring) -> list:
    """The blocks the island touches: every block the coast passes through (each segment walked at 0.5u: a segment
    can cut a block's corner between two points that stand in others -- a one-tri sliver the mint still writes), and
    every block whose middle the coast encloses (an island wider than a block covers whole ones)."""
    ring = np.asarray(ring, dtype=np.float64)
    nxt = np.roll(ring, -1, axis=0)
    steps = np.maximum(1, np.ceil(np.hypot(*(nxt - ring).T) / 0.5)).astype(int)
    pts = np.concatenate([ring[k] + (nxt[k] - ring[k]) * (np.arange(steps[k])[:, None] / steps[k])
                          for k in range(len(ring))])
    out = {(math.floor(x / 64.0), math.floor(-z / 64.0)) for x, z in pts}
    bx0, bx1 = math.floor(ring[:, 0].min() / 64.0), math.floor(ring[:, 0].max() / 64.0)
    by0, by1 = math.floor(-ring[:, 1].max() / 64.0), math.floor(-ring[:, 1].min() / 64.0)
    for bx in range(bx0, bx1 + 1):
        for by in range(by0, by1 + 1):
            if _pip(np.array([[64.0 * bx + 32.0, -(64.0 * by + 32.0)]]), ring)[0]:
                out.add((bx, by))
    return sorted(out)


def stock_land(*, disc: int = 1, lod: str = "0_1", game=None) -> set:
    """Every block the stock disc ships its own prefab for (any land, beach or coast water): not open ocean."""
    from . import discmirror as DM
    return {tuple(b) for b, parts in DM._real_parts(disc, lod, game=game).items() if parts}


def preview(ring, *, land: set, occupied) -> dict:
    """The mint's first laws for this ring: ``{"ok", "why", "where", "blocks"}``. ``land`` is
    :func:`stock_land`; ``occupied(blocks)`` returns the folders already overriding each (``{block: [folder]}``).
    Block (3, 9) is refused too (C35): the mint's census refuses it on every disc, and on a blank world no stock land
    says so first, so a big coast learned it only after a full check."""
    from . import mesh as M
    blocks = footprint(ring)
    wrapped = sorted({(M.wrap_block_col(bx), by) for bx, by in blocks})
    if any(not 0 <= by < 20 for _bx, by in wrapped):
        return {"ok": False, "why": "it runs off the top or bottom of the map", "where": [], "blocks": wrapped}
    bad = [b for b in wrapped if b in land]
    if bad:
        return {"ok": False, "why": f"it reaches real land or coast at block{'s' if len(bad) > 1 else ''} "
                                    + ", ".join(f"({a}, {b})" for a, b in bad[:4]),
                "where": [_mid(b) for b in bad], "blocks": wrapped}
    from .placement import WATER_SHRINE_BLOCK
    shrine = [b for b in wrapped if b[1] * M.GRID_COLS + b[0] == WATER_SHRINE_BLOCK]
    if shrine:                                           # the mint's census refuses it on ANY disc (the engine keys it
        return {"ok": False,                             # by block number): on a blank world nothing else says so first
                "why": "it reaches block (3, 9), which the engine loads in an order of its own (the Water Shrine's "
                       "block): keep the coast off it", "where": [_mid(b) for b in shrine], "blocks": wrapped}
    taken = occupied(wrapped)
    if taken:
        names = sorted({f for fs in taken.values() for f in fs})
        return {"ok": False, "why": f"block{'s' if len(taken) > 1 else ''} "
                                    + ", ".join(f"({a}, {b})" for a, b in sorted(taken)[:4])
                                    + f" already hold{'s' if len(taken) == 1 else ''} an edit in {', '.join(names)}",
                "where": [_mid(b) for b in sorted(taken)], "blocks": wrapped}
    return {"ok": True, "why": "", "where": [], "blocks": wrapped}


def _mid(b):
    return (64.0 * b[0] + 32.0, -(64.0 * b[1] + 32.0))


def ghost(ring, *, height: float):
    """``(tris, rim)``: the island's land as a flat fan at its height, the coast as the rim."""
    ring = np.asarray(ring, dtype=np.float64)
    rim = np.c_[ring[:, 0], np.full(len(ring), float(height)), ring[:, 1]]
    c = np.array([ring[:, 0].mean(), float(height), ring[:, 1].mean()])
    tris = np.array([[c, rim[k], rim[(k + 1) % len(rim)]] for k in range(len(rim))], dtype=np.float64)
    return tris, rim


def command(mod_folder, center, *, seed: float, radius: float = 24.0, lobes: int = 1, height: float = 3.2,
            ground: str = "grass", dry_run: bool = True, report=None, sketch=None, coast_edits=None,
            allow_overwrite: bool = False) -> list:
    """The ``world-island`` argv (after ``python -m ff9mapkit``). The seed is always given; other defaults omitted.
    A ``sketch`` (corner points on the editor's grid) places itself: ``--sketch`` in place of ``--center``, and no
    radius or lobes. ``coast_edits`` (rung C38, ``[(x, z, width, depth), ...]``): one ``--coast-edit`` each, in
    order. ``allow_overwrite`` (the coast card's Check of an island still in the draft, ``coastedit``): the dry run
    judges the island over its own blocks; a row never carries it."""
    argv = ["world-island", "--mod-folder", str(mod_folder)]
    if sketch is not None:
        from . import sketch as SK
        argv += ["--sketch", SK.fmt(sketch), "--seed", fmt_num(seed, 1.0)]
    else:
        argv += ["--center", f"{fmt_num(center[0], CENTRE_STEP)},{fmt_num(center[1], CENTRE_STEP)}",
                 "--seed", fmt_num(seed, 1.0)]
    if sketch is None and abs(float(radius) - DEFAULTS["radius"]) > 1e-9:
        argv += ["--radius", fmt_num(radius, 1.0)]
    if sketch is None and int(lobes) != DEFAULTS["lobes"]:
        argv += ["--lobes", str(int(lobes))]
    if abs(float(height) - DEFAULTS["height"]) > 1e-9:
        argv += ["--height", fmt_num(height, 0.1)]
    if ground != DEFAULTS["ground"]:
        argv += ["--ground", ground]
    if coast_edits:
        from . import sketch as SK
        for e in coast_edits:
            argv += [f"--coast-edit={SK.fmt_coast_edit(e)}"]   # one token: a negative X would read as a flag
    if allow_overwrite:
        argv.append("--allow-overwrite")
    if dry_run:
        argv.append("--dry-run")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv
