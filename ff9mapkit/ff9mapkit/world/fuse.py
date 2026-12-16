"""Cross-donor FUSE: compose several verbatim transplants into ONE contiguous custom region.

THE FUSE LAW (2026-07-09): two carried landmasses may not be knitted at the LAND -- a
coastline is a component (beach welds, shore systems, painted washes are all copy-only), so
re-drawing two coasts into each other is forbidden by every proven edit law. What CAN knit is
the WATER: sea4 is the anti-tiling quadrant band (interchangeable tiles, not directional
Wang), so a sea4-vs-sea4 block border is always legal -- it is exactly why a carried island
already sits clean next to prefab ocean. A "continent" is therefore a LAYOUT: several
complete donors in adjacent target rects, each keeping its own verbatim coast, every shared
border certified open water.

What was missing: two adjacent deploys' shared border was audited by NOTHING -- each
transplant's gates stop at its own frame (`_split_frame_pairs` deliberately treats
frame-plane pairs as benign because the frame is expected to face prefab). `fuse_layout`
closes that: it dry-runs every placement, reads the `frame_profile` each summary now emits
(per frame edge, per 4u row: the parts reaching the plane + an on-lattice flag + which
border cells deploy), and certifies every shared border row-by-row. A row passes iff EACH
side is either PREFAB (its border cell deploys nothing -- the engine renders sea prefab, the
proven configuration) or pure OPEN WATER on the lattice reaching the plane. Land, beach, a
shallow system, an off-lattice conforming vert, or a deployed cell whose content stops short
of the frame (a gap) all refuse -- e.g. the (10,17) donor's WEST frame carries its live
sea1/sea3/sea5 shore system to the border (it continues into the real neighbour in situ), so
that edge can only face prefab, never another placement.
"""
from __future__ import annotations

import math
from pathlib import Path

from .. import config
from . import transplant as TR
from .transplant import OPEN_WATER_PARTS
from . import mesh as M


def _rect(summary) -> tuple:
    (bx, by), (tw, th) = summary["cell"], summary["tsize"]
    return (int(bx), int(by), int(tw), int(th))


#: Open-water grade ranks along the real ladder shore->sea3->sea5->sea4->deep. Two fused
#: rows whose ranks sit >=2 apart (sea3 directly facing sea4, skipping the sea5 blend) form
#: an adjacency that never occurs in real data -- REPORTED per border as ``grade_jumps``,
#: not failed (prefab sea counts as deep/rank 2).
_GRADE = {"sea3": 0, "sea5": 1, "sea4": 2}


def _side_row(summary, edge: str, w: int) -> tuple:
    """Classify one side of a shared border at world 4u row/column ``w`` ->
    ``(state, parts)``: ``prefab`` (border cell deploys nothing), ``water`` (pure open
    water on-lattice reaching the plane), ``gap`` (a deployed cell whose content stops
    short of the frame), ``off-lattice``, or ``blocked:<parts>`` (land/beach/shallows
    at the frame)."""
    (bx, by, tw, th) = _rect(summary)
    fp = summary["frame_profile"][edge]
    if edge in ("E", "W"):
        block = (-(w + 1)) // 16 - by         # world z row -> edge-local block row j
        region_row = w + 16 * by
    else:
        block = w // 16 - bx                  # world x col -> edge-local block col i
        region_row = w - 16 * bx
    if block not in fp["deployed"]:
        return ("prefab", ())
    row = fp["rows"].get(str(region_row))
    if row is None:
        return ("gap", ())
    if not row["lattice"]:
        # THE STRAIT UNLOCK (study 3): an off-lattice vert on a PURE open-water row
        # cannot tear land -- it is a conforming water vert of the donor's own sheet,
        # lawful against another placement's water or prefab (the pair rule still
        # refuses it against anything else). Land/beach/shallow off-lattice stays a
        # hard refusal.
        if set(row["parts"]) <= OPEN_WATER_PARTS:
            return ("water-offlat", tuple(row["parts"]))
        return ("off-lattice", tuple(row["parts"]))
    if set(row["parts"]) <= OPEN_WATER_PARTS:
        return ("water", tuple(row["parts"]))
    return ("blocked:" + ",".join(p for p in row["parts"] if p not in OPEN_WATER_PARTS),
            tuple(row["parts"]))


def _side_state(summary, edge: str, w: int) -> str:
    return _side_row(summary, edge, w)[0]


def _shared_borders(summaries) -> list:
    """Every shared border between two placements' target rects: ``(ia, ib, edge_a,
    world_plane, [world 4u rows/cols across the overlap])`` -- ``edge_a`` is placement
    ``ia``'s facing edge (E or S; the W/N cases emit with the pair swapped)."""
    out = []
    for ia in range(len(summaries)):
        (abx, aby, atw, ath) = _rect(summaries[ia])
        for ib in range(len(summaries)):
            if ib == ia:
                continue
            (bbx, bby, btw, bth) = _rect(summaries[ib])
            if abx + atw == bbx:              # A.E touches B.W
                jlo, jhi = max(aby, bby), min(aby + ath, bby + bth)
                if jlo < jhi:
                    rows = [w for j in range(jlo, jhi)
                            for w in range(-16 * (j + 1), -16 * j)]
                    out.append((ia, ib, "E", 64.0 * bbx, rows))
            if aby + ath == bby:              # A.S touches B.N
                ilo, ihi = max(abx, bbx), min(abx + atw, bbx + btw)
                if ilo < ihi:
                    cols = [c for i in range(ilo, ihi)
                            for c in range(16 * i, 16 * (i + 1))]
                    out.append((ia, ib, "S", -64.0 * bby, cols))
    return out


_OPPOSITE = {"E": "W", "S": "N"}


#: THE MOD-TREE OCCUPANCY READ now lives beside the write seam so every world writer shares
#: ONE reader (see :func:`ff9mapkit.world.mesh.existing_overrides`). Kept as a module-local
#: name so this file's call site and its tests read unchanged.
_existing_overrides = M.existing_overrides

def fuse_layout(mod_folder: str, placements, *, disc: int = 1, lod: str = "0_1", game=None,
                allow_overwrite: bool = False, dry_run: bool = False,
                skip_mirror: bool = False,
                target_disc: int | None = None, all_sea_target: bool = False) -> dict:
    """Validate + deploy a multi-placement LAYOUT. Each placement is a dict of
    :func:`ff9mapkit.world.transplant.transplant_region` kwargs (``cell``, ``donor``,
    ``size``; optional ``rot``, ``shift``, ``tweaks``, ``strips``, ``land_margin``,
    ``extra``, ``census_samples``). Every placement must gate clean on its own; target
    rects must not overlap; every shared border must certify per the fuse law (each 4u
    row: prefab or pure on-lattice open water on BOTH sides); target cells must not
    collide with overrides already on disk (unless ``allow_overwrite`` -- re-deploying
    the same layout is the normal iteration flow). ``dry_run`` stops after validation.
    A real deploy auto-mirrors the WHOLE layout's written overrides to Disc4 in ONE pass
    after every placement lands (``skip_mirror=True`` opts out; each per-placement
    :func:`~ff9mapkit.world.transplant.transplant_region` call defers its own mirror to this).

    TWEAKED placements pass ``tweaks_factory`` (a zero-arg callable returning a FRESH
    tweak list), not ``tweaks``: tweak objects are STATEFUL (gate counters, the mint's
    pre-reconciliation mutation), and a layout run applies each placement TWICE -- the
    per-placement gate pass and then the deploy pass -- so the factory rebuilds
    between them (deterministic builders make both passes byte-identical). Plain
    ``tweaks`` stay legal for ``dry_run`` (one apply) and refuse a real deploy
    actionably. Returns ``{placements, fuse_gates, clean, deployed}``."""
    if not dry_run:
        for i, pl in enumerate(placements):
            if pl.get("tweaks") and not pl.get("tweaks_factory"):
                raise ValueError(
                    f"placement #{i} carries plain 'tweaks' on a REAL deploy -- tweak "
                    f"objects are stateful and a layout run applies each placement "
                    f"twice (gates + deploy); pass 'tweaks_factory' (a zero-arg "
                    f"builder returning a fresh list) instead")

    def _kw(pl):
        kw = dict(pl)
        kw.setdefault("shift", (0.0, 0.0))
        fac = kw.pop("tweaks_factory", None)
        if fac is not None:
            kw["tweaks"] = list(fac()) + list(kw.pop("tweaks", ()) or ())
        return kw
    # THE READ/WRITE DISC SPLIT: `disc` stays the STOCK read disc for every donor byte; `rtarget`
    # is the namespace the layout deploys into AND the one the collision pre-check must scan --
    # checking Disc1 while writing Disc9 would miss every real collision and flag phantom ones.
    rtarget = disc if target_disc is None else int(target_disc)
    summaries = []
    for pl in placements:
        summaries.append(TR.transplant_region("UNUSED", disc=disc, lod=lod, game=game,
                                              dry_run=True, target_disc=rtarget,
                                              all_sea_target=all_sea_target, **_kw(pl)))
    gates = []
    for i, s in enumerate(summaries):
        gates.append({"gate": f"placement[{i}]", "donor": s["donor"], "cell": s["cell"],
                      "ok": s["clean"],
                      "bad": [g["gate"] for g in s["gates"] if not g["ok"]]})
    rects = [_rect(s) for s in summaries]
    overlaps = []
    for a in range(len(rects)):
        (abx, aby, atw, ath) = rects[a]
        for b in range(a + 1, len(rects)):
            (bbx, bby, btw, bth) = rects[b]
            if abx < bbx + btw and bbx < abx + atw and aby < bby + bth and bby < aby + ath:
                overlaps.append([a, b])
    gates.append({"gate": "rect-overlap", "pairs": overlaps, "ok": not overlaps})
    for (ia, ib, edge, plane, rows) in _shared_borders(summaries):
        bad = []
        jumps = []
        for w in rows:
            (sa, pa) = _side_row(summaries[ia], edge, w)
            (sb, pb) = _side_row(summaries[ib], _OPPOSITE[edge], w)
            if sa not in ("prefab", "water", "water-offlat") \
                    or sb not in ("prefab", "water", "water-offlat"):
                bad.append({"row": w, "a": sa, "b": sb})
                continue
            ra = {2} if sa == "prefab" else {_GRADE[p] for p in pa}
            rb = {2} if sb == "prefab" else {_GRADE[p] for p in pb}
            if ra and rb and min(abs(x - y) for x in ra for y in rb) >= 2:
                jumps.append(w)
        gates.append({"gate": f"fuse[{ia}.{edge}|{ib}.{_OPPOSITE[edge]}]", "plane": plane,
                      "rows": len(rows), "bad": bad[:8], "n_bad": len(bad),
                      "grade_jumps": len(jumps), "ok": not bad})
    tcells = [(bx + i, by + j) for (bx, by, tw, th) in rects
              for i in range(tw) for j in range(th)]
    existing = _existing_overrides(tcells, mod_folder, disc=rtarget, lod=lod, game=game) \
        if mod_folder != "UNUSED" else []
    gates.append({"gate": "existing-overrides", "files": existing[:8],
                  "n_files": len(existing), "ok": allow_overwrite or not existing})
    clean = all(g["ok"] for g in gates)
    out = {"op": "fuse-layout", "placements": summaries, "fuse_gates": gates,
           "clean": clean, "dry_run": dry_run, "deployed": []}
    if dry_run or not clean:
        return out
    from . import discmirror as DM
    for pl in placements:
        s = TR.transplant_region(mod_folder, disc=disc, lod=lod, game=game,
                                 dry_run=False, skip_mirror=DM.DEFERRED, target_disc=rtarget,
                                 all_sea_target=all_sea_target, **_kw(pl))
        out["deployed"].extend(s["deployed"])
    DM.auto_mirror(out["deployed"], mod_folder=mod_folder, skip_mirror=skip_mirror)
    return out


# ------------------------------------------------------------- composition (audit rec 16)
#
# THE COMPOSED WORLD, one toml: the Southern Ring was built base-mint -> relief -> nav-stamp
# across many sessions of hand-ordered verbs; nothing recorded the order or refused a foreign
# overwrite. `compose_layout` extends the world-fuse toml with one table per EXISTING verb --
# each handler calls that verb's shipped Python entry point unchanged (the productized-builder
# pattern; NO new geometry code) -- runs them in the fixed three-tier order below (a literal
# ordered list, not a topological solver), and writes `world_manifest.json` beside the deploys
# (per-file md5 + the spec table that produced it, the bench_pipeline manifest pattern). A
# later compose REFUSES when a manifest-recorded file's on-disk md5 has diverged (a hand edit,
# a foreign session) unless allow_overwrite -- the per-write ownership refusal at the seam
# (audit rec 6) guards single writes; this guards the COMPOSITION.

#: The fixed execution order: base mint (placement layouts + synthetic islands) -> interior
#: relief (reads the DEPLOYED bytes the base tier wrote) -> navigation stamps (reclassify the
#: deployed water). Within a tier, rows run in document order.
COMPOSE_TIERS = (("placement", "island", "river", "sink", "morph", "beach", "transplant", "prefab"),
                 ("mountain", "forest", "hill", "terrain", "building2", "entrance2"),
                 ("coastnav", "rim_retile"))
COMPOSE_TABLES = tuple(t for tier in COMPOSE_TIERS for t in tier)


def ordered_rows(doc: dict) -> list:
    """Every compose row of ``doc`` as ``(table, index, row)`` in the order :func:`compose_layout` runs them: tier by
    tier; inside a tier, rows carrying ``step = N`` first in step order (the World tab's recipe records the order its
    edits were made in, which TOML's per-table arrays cannot), then the rest in table and document order. The
    ``[[placement]]`` rows are not included (they run as one fused step)."""
    out = []
    for tier in COMPOSE_TIERS:
        rows = []
        for t_ix, table in enumerate(tier):
            if table == "placement":
                continue
            for i, row in enumerate(doc.get(table, ())):
                step = row.get("step")
                if step is not None and (isinstance(step, bool) or not isinstance(step, int)):
                    raise ValueError(f"[[{table}]] #{i}: step must be a whole number, not {step!r}")
                rows.append(((0, step, 0, 0) if step is not None else (1, 0, t_ix, i), table, i, row))
        out += [(table, i, row) for _k, table, i, row in sorted(rows, key=lambda r: r[0])]
    return out

_MANIFEST_NAME = "world_manifest.json"
_SKIP_MARKERS = (".bak-", ".prerim")         # write-seam backups, never composition output


_MD5_SEEN: dict = {}          # path -> (size, mtime_ns, md5, when hashed): this process's last hash of each file


def _world_tree_md5(mod_root: Path) -> dict:
    """``relpath -> md5`` over the mod folder's WorldMap tree (backups + the manifest and
    ledger excluded) -- the before/after snapshot that attributes files to compose steps. A file whose size and
    time stand since this process hashed it is the bytes it hashed, unless it was written within
    ``draft.RACY_NS`` of that hash (the racy-clean rule): the after walk re-read every file (PERF.md 5)."""
    import hashlib
    import stat
    import time
    from .draft import RACY_NS
    root = mod_root / "FF9_Data" / "WorldMap"
    out = {}
    if not root.is_dir():
        return out
    from .mesh import LEDGER_NAME
    for p in sorted(root.rglob("*")):
        if p.name in (_MANIFEST_NAME, LEDGER_NAME) or any(m in p.name for m in _SKIP_MARKERS):
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        key = str(p)
        seen = _MD5_SEEN.get(key)
        if seen is not None and seen[:2] == (st.st_size, st.st_mtime_ns) and st.st_mtime_ns < seen[3] - RACY_NS:
            h = seen[2]
        else:
            now = time.time_ns()
            h = hashlib.md5(p.read_bytes()).hexdigest()
            _MD5_SEEN[key] = (st.st_size, st.st_mtime_ns, h, now)
        out[p.relative_to(mod_root).as_posix()] = h
    return out


def manifest_step(mod_folder, label: str, spec: dict, write, *, game=None, allow_overwrite: bool = False):
    """Run ONE writer outside :func:`compose_layout` under the compose's own manifest law: THE MANIFEST DRIFT GATE
    first (refuses -- ``ValueError`` -- when a manifest-recorded file has diverged on disk, unless ``allow_overwrite``),
    then ``write()``, then one ``world_manifest.json`` entry naming every file it changed. What a writer that is
    not a fuse row (a TURNED prefab: ``prefab.write_turned``) owes the folder, so a later compose sees its files.
    Returns ``write()``'s value."""
    import json
    from datetime import datetime, timezone
    mod_root = config.find_game_path(game) / mod_folder
    man_path = mod_root / "FF9_Data" / "WorldMap" / _MANIFEST_NAME
    old = json.loads(man_path.read_text(encoding="utf-8")) if man_path.is_file() else None
    pre = _world_tree_md5(mod_root)
    recorded: dict = {}
    for e in (old or {}).get("entries", ()):
        recorded.update(e.get("files", {}))
    drift = sorted(p for p, h in recorded.items() if p in pre and pre[p] != h)
    if drift and not allow_overwrite:
        raise ValueError(f"manifest-drift: {len(drift)} file(s) the folder's world_manifest.json recorded have "
                         f"changed on disk since (e.g. {drift[:3]}): refusing to build over them (allow_overwrite "
                         f"waives this gate)")
    out = write()
    post = _world_tree_md5(mod_root)
    changed = {p: h for p, h in post.items() if pre.get(p) != h}
    if changed:
        man_path.parent.mkdir(parents=True, exist_ok=True)
        entries = list((old or {}).get("entries", ())) + [
            {"table": label, "spec": spec, "files": changed,
             "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}]
        man_path.write_text(json.dumps({"op": "compose", "entries": entries}, indent=1), encoding="utf-8")
    return out


def _parse_block_rect(spec) -> list:
    """``"BX,BY"`` / ``"BX0-BX1,BY0-BY1"`` (either axis a range) or an explicit list of
    ``[x, y]`` pairs -> block tuples (the world-mountain --donor grammar)."""
    if not isinstance(spec, str):
        return [tuple(int(v) for v in c) for c in spec]

    def rng(s):
        if "-" in s:
            a, b = s.split("-")
            return list(range(int(a), int(b) + 1))
        return [int(s)]
    xs, ys = spec.split(",")
    return [(x, y) for x in rng(xs) for y in rng(ys)]


def _row_point(table: str, row: dict) -> tuple:
    """``(wx, wz), exact`` from a row's ``center`` (exact) or ``near`` (snap) key, folded into the mapped window as the
    verbs fold theirs (``cli._parse_world_point``: THE ONE SPELLING)."""
    from .frames import wrap_world_xz
    if "center" in row:
        wx, wz = (float(v) for v in row["center"])
        return wrap_world_xz(wx, wz), True
    if "near" in row:
        wx, wz = (float(v) for v in row["near"])
        return wrap_world_xz(wx, wz), False
    raise ValueError(f"[[{table}]] needs center=[wx,wz] or near=[wx,wz]")


def _strict_keys(table: str, row: dict, allowed: set) -> None:
    bad = sorted(set(row) - allowed)
    if bad:
        raise ValueError(f"[[{table}]]: unknown key(s) {bad} -- allowed: {sorted(allowed)}")


def compose_layout(mod_folder: str, doc: dict, *, placements=(), disc: int = 1,
                   lod: str = "0_1", game=None, allow_overwrite: bool = False,
                   dry_run: bool = False, skip_mirror: bool = False,
                   target_disc: int | None = None, all_sea_target: bool = False) -> dict:
    """Run a composed layout ``doc`` (parsed toml) through the fixed tier order. Each table
    row calls its verb's existing entry point with the kwargs it already accepts; unknown
    keys refuse (typo protection). ``placements`` is the CLI-parsed ``[[placement]]`` list
    (tweak factories attached) and runs through :func:`fuse_layout` as tier 0's first step.

    A REAL run stops at the first failing step (later tiers read the deployed bytes the
    earlier tiers wrote; there is nothing sound to continue onto) -- already-deployed
    earlier steps stay, and every remaining step is reported ``skipped``. A DRY run reports
    every step against the CURRENT on-disk state: a relief row aimed at an island the same
    doc has not deployed yet will honestly fail its read (a stack that does not exist
    cannot be dry-run).

    LAYERED OVERWRITE DEFENSE (deliberate, measured live): ``allow_overwrite`` waives THIS
    function's manifest-drift gate only. The per-write ownership refusal at the seam
    (:func:`ff9mapkit.world.mesh.deploy_override`, audit rec 6) still fires on a file whose
    bytes match no ledger sha -- that law guards OTHER SESSIONS' work and has its own lever
    (``FF9_WORLD_FORCE_OVERWRITE``). A compose flag that silently forced the seam would let
    one reflexive ``--allow-overwrite`` steamroll a concurrent session's deploys.

    Returns ``{op, gates, clean, dry_run, manifest}`` -- ``gates`` carries the drift gate
    plus one gate per step (with the files each real step wrote)."""
    import json
    rtarget = disc if target_disc is None else int(target_disc)
    # A [[morph]] row reshapes the game's own coast on the compose disc (world-transplant --in-place --disc N), and
    # the game has two maps: disc 1's (discs 2 and 3 use it too) and disc 4's. Any other disc is refused here, before
    # a step runs, not after the earlier tiers have deployed (tests/test_world_morphs_disc.py)
    for t in ("morph", "beach"):                          # (a new beach is an in-place morph too: rung C42)
        if doc.get(t) and disc not in (1, 4):
            raise ValueError(f"[[{t}]] reshapes a coast of the game's own map, which has two maps: disc 1's (discs 2 "
                             f"and 3 use it too) and disc 4's. Compose with --disc 1 or --disc 4, not --disc {disc}.")
    game_path = config.find_game_path(game)
    mod_root = game_path / mod_folder
    man_path = mod_root / "FF9_Data" / "WorldMap" / _MANIFEST_NAME

    # ---- THE MANIFEST DRIFT GATE: refuse to build over diverged bytes -------------------
    old_manifest = json.loads(man_path.read_text(encoding="utf-8")) if man_path.is_file() \
        else None
    pre = _world_tree_md5(mod_root)
    recorded: dict = {}
    for e in (old_manifest or {}).get("entries", ()):        # later entries win
        recorded.update(e.get("files", {}))
    drift = sorted(p for p, h in recorded.items() if p in pre and pre[p] != h)
    gates = [{"gate": "manifest-drift", "diverged": drift[:8], "n_diverged": len(drift),
              "recorded": len(recorded), "ok": allow_overwrite or not drift}]
    if drift and not allow_overwrite and not dry_run:
        return {"op": "compose", "gates": gates, "clean": False, "dry_run": dry_run,
                "manifest": str(man_path)}

    # ---- the per-table runners (each calls the verb's shipped entry point) --------------
    def _island_runner(row):
        from . import island as I
        _strict_keys("island", row, {"center", "cell", "sketch", "radius", "height", "patches",
                                     "seed", "lobes", "rim_run", "flat", "ground",
                                     "relief_amp", "relief_seed", "coastnav",
                                     "coastnav_policy", "prefab_frame", "coast_edits"})
        ren = {"radius": "base_radius", "height": "land_height", "patches": "n_patches"}
        kw = {ren.get(k, k): v for k, v in row.items() if k not in ("center", "cell", "sketch", "coast_edits")}
        if row.get("coast_edits"):                           # world-island --coast-edit's own call (rung C38)
            edits = row["coast_edits"]
            if not isinstance(edits, list) or not all(isinstance(e, list) and len(e) == 4 for e in edits):
                raise ValueError("[[island]] coast_edits = [[x, z, width, depth], ...]")
            kw["coast_edits"] = [tuple(float(v) for v in e) for e in edits]
        if "sketch" in row:                                  # a drawn island: world-island --sketch's own call
            if "center" in row or "cell" in row:
                raise ValueError("[[island]] sketch = [[wx,wz], ...] places itself: no center or cell beside it")
            kw["sketch"] = [(float(p[0]), float(p[1])) for p in row["sketch"]]
        elif "center" in row:
            kw["center"] = tuple(float(v) for v in row["center"])
        elif "cell" in row:
            kw["cell"] = tuple(int(v) for v in row["cell"])
        else:
            raise ValueError("[[island]] needs center=[wx,wz], cell=[bx,by] or sketch=[[wx,wz], ...]")
        # allow_overwrite must reach the mint too: compose's own existing-overrides check
        # (:func:`_existing_overrides`, called from `fuse_layout`) covers the TRANSPLANT tier
        # only, so without this an [[island]] row bypassed the occupancy gate entirely.
        return I.landmass(mod_folder, disc=disc, lod=lod, game=game, dry_run=dry_run,
                          skip_mirror=skip_mirror, target_disc=target_disc,
                          all_sea_target=all_sea_target, allow_overwrite=allow_overwrite, **kw)

    def _river_runner(row):
        # world-river's ONE pipeline (river.deploy, RUNG5.md 5b), so a recipe writes the CLI's bytes. A base-tier
        # row: it mints its own island, and a later relief row can target that island (relief reads deployed bytes).
        from . import river as R
        _strict_keys("river", row, {"donor", "at", "area", "apron", "move_from"})
        name = row.get("donor", "cluster-c")
        if name not in R.RIVER_DONORS:
            raise ValueError(f"[[river]] donor {name!r} is not a river donor: {sorted(R.RIVER_DONORS)}")
        donor = R.RIVER_DONORS[name]
        if disc != donor.disc or rtarget != donor.disc or lod != "0_1":
            raise ValueError(f"[[river]] writes disc {donor.disc} lod 0_1 (and the disc-4 mirror), not disc {disc} "
                             f"-> target {rtarget} lod {lod}")
        if "at" not in row:
            raise ValueError('[[river]] needs at = [dx, dz] (world units, whole 64u blocks), or "auto" on a dry run')
        at = row["at"]
        offset = None if isinstance(at, str) and at.strip().lower() == "auto" else \
            tuple(float(v) for v in (at.split(",") if isinstance(at, str) else at))
        if offset is None and not dry_run:
            raise ValueError('[[river]] at = "auto" resolves on a dry run only -- a recipe must re-run to the same '
                             "cells: copy the placement the dry run printed into at")
        # B1 is never waived here, allow_overwrite or not: a river over another deploy renders a mix of the two.
        # Re-running a recipe over its own river is `world-river --remove --at DX,DZ` first (the ledger rows carry
        # the world-river pipeline tag, so the removal owns them though world-fuse wrote them).
        # move_from = [dx, dz]: world-river --move-from, the river at that placement moved here (the World tab's
        # "Move the river" row): its old files are free for the gates, and taken out only once every gate is green
        mf = row.get("move_from")
        move_from = None if mf is None else tuple(float(v) for v in (mf.split(",") if isinstance(mf, str) else mf))
        d = R.deploy(mod_folder, donor=donor, offset=offset, area=row.get("area"),
                     apron=bool(row.get("apron", True)), dry_run=dry_run, skip_mirror=skip_mirror, game=game,
                     move_from=move_from)
        where = f"at = [{d.comp.offset[0]:g}, {d.comp.offset[1]:g}], {len(d.cells)} cells"
        if d.red:
            raise ValueError(f"world-river refused ({where}) -- "
                             + "; ".join(f"{g}: {m.removeprefix(g + ': ')}" for g, m in d.red))
        print(f"[[river]] {name}: {where}" + (f", would deploy {d.rep['files']} files" if dry_run
                                              else f", deployed {len(d.written)} files"))
        return d

    def _relief_runner(table, row):
        from . import handles as HD
        from . import interior as IN
        pt, exact = _row_point(table, row)
        loc = dict(center=pt if exact else None, near=None if exact else pt)
        # The row's keys are the verb's handles on the row surface (world/handles.py, the table the
        # CLI's parser is built from too), passed through unclamped: the ceilings live in the verb,
        # so a recipe and the CLI refuse alike. An absent key is the handle's own default, so a row
        # without one carves the bytes it always did.
        _strict_keys(table, row, HD.row_keys(table))

        def arg(name):
            return float(row.get(name, HD.handle(table, name).default))
        if table == "hill":
            radius = arg("radius")
            reach = max(96.0, radius + 10.0)
        else:
            reach = arg("reach")
        rot = None if "rot" not in row else float(row["rot"])
        blocks = IN.read_deployed_blocks(mod_folder, near=pt, reach=reach, disc=disc,
                                         game=game, target_disc=target_disc)
        stack = IN.read_deployed_stack(mod_folder, blocks, disc=disc, game=game, target_disc=target_disc)
        soup = IN.soup_from_blocks(blocks)
        if table == "forest":
            spec = row.get("donor", IN.FOREST_DONOR)
            donor = tuple(int(v) for v in (spec.split(",") if isinstance(spec, str) else spec))
            res = IN.carve_forest(soup, donor=donor, disc=disc, game=game,
                                  spread=arg("spread"), rot_deg=rot, **loc)
            IN.census_gate(res["changed"], disc=disc, game=game,
                           probe=(res["center"], 37), baseline=blocks, stack=stack)
        elif table == "hill":
            res = IN.build_hill(soup, height=arg("height"), radius=radius, **loc)
            IN.census_gate(res["changed"], disc=disc, game=game, baseline=blocks, stack=stack)
        else:                                                # mountain
            extra = {"ground": row["ground"]} if "ground" in row else {}
            donor = _parse_block_rect(row.get("donor", [IN.MOUNTAIN_DONOR]))
            from .donors import catalog_alcove, home_ground_note
            note = home_ground_note(donor, row.get("ground", "grass"))
            if note:
                print(note)
            res = IN.carve_mountain(soup, donor=donor, disc=disc, game=game,
                                    alcove=catalog_alcove(donor) or "auto",
                                    rock_height=arg("rock_height"), spread=arg("spread"),
                                    rot_deg=rot, prefab_frame=bool(row.get("prefab_frame", False)),
                                    **loc, **extra)
            IN.census_gate(res["changed"], disc=disc, game=game, baseline=blocks,
                           parts=IN.census_parts(res), stack=stack)
        if not dry_run:
            from . import discmirror as DM
            written = list(IN.deploy_changed(res["changed"], mod_folder=mod_folder,
                                             disc=disc, game=game, skip_mirror=DM.DEFERRED,
                                             target_disc=target_disc))
            if table == "mountain":
                written += list(IN.deploy_mountain_parts(res, mod_folder=mod_folder,
                                                         disc=disc, game=game,
                                                         skip_mirror=DM.DEFERRED,
                                                         target_disc=target_disc))
            DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror)
        return res

    def _coastnav_runner(row):
        from . import coastnav as CN
        _strict_keys("coastnav", row, {"cells", "policy", "disc"})
        cells = [tuple(int(v) for v in c) for c in row["cells"]] if "cells" in row else None
        return CN.stamp(mod_folder, disc=int(row.get("disc", rtarget)), cells=cells,
                        policy=row.get("policy", "land-anywhere"),
                        deploy=not dry_run, game=game, skip_mirror=skip_mirror)

    def _rim_runner(row):
        from . import rimretile as RR
        _strict_keys("rim_retile", row, {"cells", "donor", "size"})
        cells = [tuple(int(v) for v in c) for c in row["cells"]]
        dx, dy = (int(v) for v in row["donor"])
        size = row.get("size", "1x1")
        nx, ny = (tuple(int(v) for v in size.lower().split("x")) if isinstance(size, str)
                  else (int(size[0]), int(size[1])))
        donors = [(dx + i, dy + j) for j in range(ny) for i in range(nx)]
        rep = RR.rim_retile(mod_folder, cells, donors, disc=disc, target_disc=target_disc,
                            game=game, apply=not dry_run, skip_mirror=skip_mirror)
        if rep.get("refused"):
            raise ValueError(f"rim-retile refused: {rep['refused']}")
        return rep

    def _sink_runner(row):
        # world-sink's own call, with the CLI's disc-4 REPLAY (where disc 4's blocks differ, the same sink runs again
        # on disc 4's own island), so a [[sink]] row writes the bytes `world-sink` writes
        from . import discmirror as DM
        from . import transplant as TR
        _strict_keys("sink", row, {"at", "cluster", "allow_entrances", "fresh"})
        if rtarget != disc:
            raise ValueError(f"[[sink]] sinks one of the game's own islands (disc {disc}); not into disc {rtarget}")
        if "at" not in row:
            raise ValueError("[[sink]] needs at = [wx, wz] (a point on the island)")
        at = tuple(float(v) for v in row["at"])
        kw = dict(game=game, dry_run=dry_run, fresh=bool(row.get("fresh", False)), allow_overwrite=allow_overwrite,
                  allow_entrances=bool(row.get("allow_entrances", False)), cluster=bool(row.get("cluster", False)))

        def replay(d):
            s4 = TR.sink(mod_folder, at, disc=d, skip_mirror=DM.REPLAY, replay=replay, **kw)
            if not s4["clean"]:
                raise ValueError(f"world-sink --disc {d} refused the same island")
        s = TR.sink(mod_folder, at, disc=disc, skip_mirror=skip_mirror, replay=replay, **kw)
        if not s["clean"]:
            bad = sorted({g.get("gate", "?") for r in s["per_block"].values() for g in r["gates"] if not g.get("ok")})
            raise ValueError(f"world-sink refused the island at ({at[0]:g}, {at[1]:g}): {', '.join(bad) or 'not clean'}")
        from .sinkedit import is_draft
        if not dry_run and not skip_mirror and is_draft(mod_folder, game):
            # A DRAFT CANNOT MIRROR (no bundles): its disc-4 half is the replay's own call, as the World tab's Accept
            # makes it (world.sinkedit), so a recipe opened into a draft writes the draft the tab wrote
            try:
                ok4 = TR.sink(mod_folder, at, disc=4, skip_mirror=True, replay=None, **kw)["clean"]
            except (ValueError, FileNotFoundError):
                ok4 = False
            print(f"[[sink]] disc 4 (the draft's own step): {'sunk' if ok4 else 'refused, disc 4 keeps its island'}")
        return s

    def _morph_runner(row):
        # `world-transplant --in-place` itself (its tweak builders, its gates and its disc-4 replay): the row is that
        # command's own arguments, parsed by the CLI's parser, so a recipe writes the bytes the command writes. It
        # morphs the compose disc, as [[sink]] sinks it: disc 1 (its disc-4 half the mirror's or the replay's), or
        # disc 4 alone -- it used to run disc 1 whatever the compose disc was
        from .. import cli
        from .coastedit import VERBS, command
        from .sinkedit import is_draft
        _strict_keys("morph", row, {"cell", "verb", "window", "depth", "allow_entrances"})
        if rtarget != disc:
            raise ValueError(f"[[morph]] morphs the game's own coast in place (disc {disc}); not into disc {rtarget}")
        if row.get("verb") not in VERBS:
            raise ValueError(f"[[morph]] verb must be one of {list(VERBS)}, not {row.get('verb')!r}")
        (x0, z0), (x1, z1) = row["window"]
        spec_str = f"{float(x0):.4f},{float(z0):.4f}:{float(x1):.4f},{float(z1):.4f}:{float(row['depth']):g}"
        ent = bool(row.get("allow_entrances", False))
        calls = [command(mod_folder, row["cell"], row["verb"], spec_str, disc=disc, skip_mirror=skip_mirror,
                         allow_entrances=ent, dry_run=dry_run)]
        if disc == 1 and not dry_run and not skip_mirror and is_draft(mod_folder, game):
            # A DRAFT CANNOT MIRROR: its disc-4 half is the replay's own call (world.coastedit), as the tab makes it
            calls.append(command(mod_folder, row["cell"], row["verb"], spec_str, disc=4, skip_mirror=True,
                                 allow_entrances=ent, dry_run=False))
        for k, argv in enumerate(calls):
            ns = cli.build_parser().parse_args((["--game", str(game)] if game is not None else []) + argv)
            code = cli._cmd_world_transplant(ns)
            if code != 0 and k == 0:
                raise ValueError(f"world-transplant --in-place --{row['verb']} refused at cell {tuple(row['cell'])}")
            if code != 0:
                print("[[morph]] disc 4 (the draft's own step): refused, disc 4 keeps its own coast")

    def _beach_runner(row):
        # A NEW BEACH (rung C42): `world-transplant --in-place --virgin-mint` itself, the row being the command's own
        # specs (world.beachedit), on the compose disc as [[morph]] -- a draft's disc-4 half its own replay call
        from .. import cli
        from .beachedit import command
        from .sinkedit import is_draft
        _strict_keys("beach", row, {"cell", "virgin_mint", "bank_lower", "graft_parts"})
        if rtarget != disc:
            raise ValueError(f"[[beach]] adds a beach to the game's own coast in place (disc {disc}); not into disc "
                             f"{rtarget}")
        kw = dict(bank=row.get("bank_lower"), graft=bool(row.get("graft_parts", False)))
        calls = [command(mod_folder, row["cell"], str(row["virgin_mint"]), disc=disc, skip_mirror=skip_mirror,
                         dry_run=dry_run, **kw)]
        if disc == 1 and not dry_run and not skip_mirror and is_draft(mod_folder, game):
            calls.append(command(mod_folder, row["cell"], str(row["virgin_mint"]), disc=4, skip_mirror=True,
                                 dry_run=False, **kw))
        for k, argv in enumerate(calls):
            ns = cli.build_parser().parse_args((["--game", str(game)] if game is not None else []) + argv)
            code = cli._cmd_world_transplant(ns)
            if code != 0 and k == 0:
                raise ValueError(f"world-transplant --in-place --virgin-mint refused at cell {tuple(row['cell'])}")
            if code != 0:
                print("[[beach]] disc 4 (the draft's own step): refused, disc 4 keeps its own coast")

    def _transplant_runner(row):
        # `world-transplant` itself, the single-cell carry: NOT [[placement]], whose fused path (transplant_region and
        # the fuse gates) refuses carries the single-cell command makes (measured: the beach island at (3,5) rot 90,
        # land-fit) -- so a recipe row writes the command's bytes only through the command
        from .. import cli
        _strict_keys("transplant", row, {"cell", "donor", "rot", "size"})
        c = "{},{}".format(*(int(v) for v in row["cell"]))
        d = "{},{}".format(*(int(v) for v in row["donor"]))
        # a multi-block unit (size) runs --shift 0,0, as the editor's command does (transplantedit.command)
        size = ["--size", "{}x{}".format(*(int(v) for v in row["size"])), "--shift", "0,0"] \
            if row.get("size") and tuple(int(v) for v in row["size"]) != (1, 1) else []
        argv = (["--game", str(game)] if game is not None else []) + [
            "world-transplant", "--mod-folder", str(mod_folder), "--cell", c, "--donor", d,
            "--rot", str(int(row.get("rot", 0)))] + size + (["--skip-mirror"] if skip_mirror else []) + \
            (["--dry-run"] if dry_run else [])
        # a blank world's recipe (editor rung C34): the carry writes ITS namespace, onto its open sea -- without these
        # the row replayed the World tab's Carry a coast into Disc1, the game's own world, beside the blank one
        if target_disc is not None:
            argv += ["--target-disc", str(rtarget)]
        if all_sea_target:
            argv.append("--all-sea-target")
        if cli._cmd_world_transplant(cli.build_parser().parse_args(argv)) != 0:
            raise ValueError(f"world-transplant refused the carry of {d} to {c}")

    def _prefab_runner(row):
        # `world-prefab`'s ONE pipeline (world/prefab.py place): its clear window, the staged identity against the
        # catalog, its own compose of the prefab's rows, and the written land's identity -- so a recipe places the
        # land the catalog names, exactly as the World tab's card and the command do
        from . import prefab as PF
        _strict_keys("prefab", row, {"name", "cell", "turn"})
        from .draft import BLANK_DISC
        if disc != 1 or rtarget not in (1, BLANK_DISC) or lod != "0_1":
            raise ValueError(f"[[prefab]] places on disc 1 (its disc-4 copy is the mirror's) or into a blank world "
                             f"(--target-disc {BLANK_DISC}), lod 0_1 -- not disc {disc} -> {rtarget} lod {lod}")
        if "name" not in row or "cell" not in row:
            raise ValueError("[[prefab]] needs name = \"...\" and cell = [bx, by]")
        try:
            PF.place(str(row["name"]), tuple(int(v) for v in row["cell"]), mod_folder, game=game, dry_run=dry_run,
                     skip_mirror=skip_mirror, allow_overwrite=allow_overwrite, turn=int(row.get("turn", 0)),
                     target_disc=rtarget if rtarget != 1 else None)
        except PF.PrefabRefused as e:
            raise ValueError(str(e)) from e

    def _placement_runner(_row):
        out = fuse_layout(mod_folder, list(placements), disc=disc, lod=lod, game=game,
                          allow_overwrite=allow_overwrite, dry_run=dry_run,
                          skip_mirror=skip_mirror, target_disc=target_disc,
                          all_sea_target=all_sea_target)
        if not out["clean"]:
            bad = [g["gate"] for g in out["fuse_gates"] if not g["ok"]]
            raise ValueError(f"fuse layout refused: {', '.join(bad)}")
        return out

    def _terrain_runner(row):
        # world-terrain's own call (terrain.reshape), so a [[terrain]] row writes the bytes the verb writes; on a
        # real folder its mirror copies or replays disc 4 as the CLI's does
        from . import terrain as T
        _strict_keys("terrain", row, {"at", "radius", "op", "amount", "height", "falloff", "form", "when"})
        form, when = int(row.get("form", 1)), row.get("when")
        if (form == 2) != (when is not None):
            raise ValueError("[[terrain]] form = 2 and when go together (the ground a cell shows once the story "
                             "reaches the condition), or neither")
        if "at" not in row or "radius" not in row:
            raise ValueError("[[terrain]] needs at = [wx, wz] and radius")
        op = row.get("op", "raise")
        if op not in ("raise", "lower", "flatten"):
            raise ValueError(f"[[terrain]] op is raise, lower or flatten, not {op!r}")
        if op == "flatten" and "height" not in row:
            raise ValueError("[[terrain]] op = \"flatten\" needs height (the level it flattens to)")
        if op != "flatten" and "amount" not in row:
            raise ValueError(f"[[terrain]] op = \"{op}\" needs amount")
        kw = dict(at=tuple(float(v) for v in row["at"]), radius=float(row["radius"]),
                  amount=None if op == "flatten" else (1.0 if op == "raise" else -1.0) * abs(float(row["amount"])),
                  flatten=op == "flatten", height=float(row["height"]) if op == "flatten" else None,
                  falloff=str(row.get("falloff", "smooth")), game=game, dry_run=dry_run,
                  allow_overwrite=allow_overwrite)
        if form == 2:
            kw.update(form=2, when=str(when))
        s = T.reshape(mod_folder, disc=disc, skip_mirror=skip_mirror, target_disc=target_disc, **kw)
        if not s["blocks"]:
            raise ValueError(f"world-terrain moved nothing at ({kw['at'][0]:g}, {kw['at'][1]:g}): no land under "
                             "the disc")
        from .sinkedit import is_draft
        # (a story stamp's disc-4 half is the verb's own replay, which arms and edits disc 4 in a draft too)
        if form == 1 and not dry_run and not skip_mirror and target_disc is None and is_draft(mod_folder, game):
            # A DRAFT CANNOT MIRROR (no bundles): its disc-4 half is the replay's own call, as the World tab's
            # Accept makes it (world.terrainedit), so a recipe opened into a draft writes the draft the tab wrote
            try:
                ok4 = bool(T.reshape(mod_folder, disc=4, skip_mirror=True, **kw)["blocks"])
            except (ValueError, FileNotFoundError):
                ok4 = False
            print(f"[[terrain]] disc 4 (the draft's own step): "
                  f"{'reshaped' if ok4 else 'refused or no land, disc 4 keeps its ground'}")
        return s

    def _story_runner(table, row):
        # THE STORY CARD'S BUILDING AND ENTRANCE (rung C29): world-forms --building2/--entrance2 --when, the verb's own
        # call; it plans disc 4 and arms both discs itself (a draft too), so there is no second call
        from . import formentrance as FE, formobject as FO
        if target_disc is not None:
            raise ValueError(f"[[{table}]] is a disc-1 story change (disc 4 follows it); not on a synthetic world")
        key = "building" if table == "building2" else "mode"
        _strict_keys(table, row, {"cell", key, "when"} | ({"at"} if table == "building2" else set()))
        if "cell" not in row or key not in row or "when" not in row:
            raise ValueError(f"[[{table}]] needs cell = [x, y], {key} and when")
        x, y = (int(v) for v in row["cell"])
        if table == "building2":
            return FO.apply(mod_folder, x, y, str(row["building"]),
                            at=tuple(float(v) for v in row["at"]) if row.get("at") else None, disc=disc, game=game,
                            dry_run=dry_run, replay_disc4=not skip_mirror, when=str(row["when"]))
        return FE.apply(mod_folder, x, y, str(row["mode"]), disc=disc, game=game, dry_run=dry_run,
                        replay_disc4=not skip_mirror, when=str(row["when"]))

    runners = {"island": _island_runner, "river": _river_runner, "sink": _sink_runner, "morph": _morph_runner,
               "beach": _beach_runner,
               "transplant": _transplant_runner, "prefab": _prefab_runner, "terrain": _terrain_runner,
               "building2": lambda row: _story_runner("building2", row),
               "entrance2": lambda row: _story_runner("entrance2", row),
               "coastnav": _coastnav_runner, "rim_retile": _rim_runner}

    steps = []                                               # (label, table, spec, runner)
    if placements:                                           # tier 0's first step, as before
        steps.append(("placement[]", "placement", {"count": len(placements)}, _placement_runner))
    for table, i, row in ordered_rows(doc):
        run = (runners[table] if table in runners
               else (lambda row, table=table: _relief_runner(table, row)))
        steps.append((f"{table} #{i}", table, {k: v for k, v in row.items() if k != "step"}, run))

    # ---- run in order, attributing written files per step -------------------------------
    entries = []
    aborted = False
    base = set(COMPOSE_TIERS[0])
    base_dry = []                                            # base-tier steps a dry run did not deploy
    for (label, table, spec, run) in steps:
        if aborted:
            gates.append({"gate": label, "ok": False,
                          "skipped": "an earlier step failed (later tiers read its deploys)"})
            continue
        try:
            run(spec)
            post = _world_tree_md5(mod_root) if not dry_run else pre
            changed = {p: h for p, h in post.items() if pre.get(p) != h}
            pre = post
            gates.append({"gate": label, "files": len(changed), "ok": True})
            entries.append({"table": label, "spec": spec, "files": changed})
            if dry_run and table in base:
                base_dry.append(label)
        except (ValueError, FileNotFoundError) as e:
            msg = str(e)
            if base_dry and table not in base:              # name WHY a relief row cannot read its island
                msg += (f" [dry run: {', '.join(base_dry)} in this recipe was not deployed, so this row read the "
                        "folder as it is now -- deploy the base tier first, or dry-run the relief rows after it]")
            gates.append({"gate": label, "ok": False, "error": msg})
            if not dry_run:
                aborted = True
    clean = all(g["ok"] for g in gates)
    if not dry_run and entries:
        from datetime import datetime, timezone
        doc_out = {"op": "compose",
                   "entries": list((old_manifest or {}).get("entries", ())) + [
                       {**e, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                       for e in entries]}
        man_path.parent.mkdir(parents=True, exist_ok=True)
        man_path.write_text(json.dumps(doc_out, indent=1), encoding="utf-8")
    return {"op": "compose", "gates": gates, "clean": clean, "dry_run": dry_run,
            "manifest": str(man_path)}
