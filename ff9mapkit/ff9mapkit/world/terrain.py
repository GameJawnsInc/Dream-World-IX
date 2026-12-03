"""Author walkable overworld TERRAIN -- raise/lower/flatten/ridge the ground by RESHAPING the stock mesh (no DLL).

Hard-won in-game lessons this encodes:
  * RESHAPE, don't OVERLAY. Displacing the EXISTING terrain verts keeps a SINGLE walkmesh surface, so the player
    walks on it. Overlaying a NEW mesh on top leaves the stock ground underneath, and the movement ground-raycast
    (from ``player.y + 2.34`` down, plus a per-frame triangle cache, ``w_nwpHit`` / ``WMPhysics.cs`` -- grep
    ``w_nwpHit`` for the current line; the patch stack shifts it release to release, e.g. ~ff9.cs:7221 post-s39)
    keeps hitting that stock surface -> the overlay is non-walkable decoration, never ground you climb.
  * WORLD-SPACE, MULTI-BLOCK. A reshape wider than one 64u block is applied to EVERY block it touches with the SAME
    world center/radius/amount, so shared block-edge verts move identically -> seamless (no cut/crack at the grid).
    That holds for Terrain-Terrain only: the other parts are never written, so every Terrain vertex they share is
    PINNED (see :func:`reshape`), and the stitch gate refuses any tear.
  * Blocks are LOCAL-frame; ``deform_*`` take ``world_origin`` and read a block's verts (local) + origin to test the
    world distance, so the frame is handled here.

Each touched land block gets a loose Terrain ``.ff9mesh`` override (the ``s34`` engine patch loads it); sea blocks are
skipped. APPLY via the world-scene reload (~ -> World -> "Reload overworld on state", or exit to a field and return)
-- the rebuild re-reads every loose override, no relaunch (playtest-proven 2026-08-04). Reshape keeps tangents/UVs,
so the ground keeps its stock texture + walkability topograph.
"""
from __future__ import annotations

import dataclasses
import math

BLOCK = 64
#: how far (XZ, u) a Terrain edit fades in from a held seam weld (THE STITCH PINS): one 4u lattice step. Measured
#: over the study's 5,292 seam-centred tear-sweep edits (``stitch_postfix.py``): a hard pin (0) leaves a lip where a
#: held vertex sits beside a moved one (581 edits gained a one-way edge, vs 91 before the fix); 4u brings that to 112
#: and keeps 70% of the edit's displacement; 8u keeps only 48%
SEAM_TAPER = 4.0
from .mesh import GRID_COLS as GRID_X, GRID_ROWS as GRID_Y  # noqa: E402  the authoritative 24x20 grid


def _block_index_range(minx: float, maxx: float, minz: float, maxz: float):
    """Block ``(bx, by)`` index ranges whose 64u footprints overlap the world-XZ box (Z negated: by = floor(-z/64))."""
    bx0, bx1 = int(math.floor(minx / BLOCK)), int(math.floor(maxx / BLOCK))
    by0, by1 = int(math.floor(-maxz / BLOCK)), int(math.floor(-minz / BLOCK))
    return bx0, bx1, by0, by1


#: on canopy (topographs 36-38) the on-foot actor stands this far below the surface (in game to 0.0015u, terrain
#: study RESULTS section 2), so from a canopy tile the walk ray reaches only WALK_RAY_START - CANOPY_SINK above it
CANOPY_TOPOS = (36, 37, 38)
CANOPY_SINK = 1.171875


def _climb_barrier(rise: float, run: float, reach: float) -> bool:
    """Can the walker NOT climb an edge of this rise over this run? Per tick he moves WALK_SPEED (0.4375u) and finds
    ground at most ``reach`` above him (the walk ray's start, 2.34375u). An edge longer than a step is a barrier above
    that slope (~79.4 deg); a shorter one is crossed within one tick, so only its rise counts. In game (terrain study
    RESULTS section 6) a ~1u vertical step was climbed at all three lines and a 2.5-3u one refused at all three: the
    slope rule alone called both walls."""
    from .placement import WALK_SPEED
    return rise > reach * max(run, WALK_SPEED) / WALK_SPEED


class ReshapeRefused(ValueError):
    """A reshape a gate refused: ``gate`` names it ("walk", "stitch"), ``where`` holds the world ``(x, z)`` points
    to mark. The message is the text the verb always printed."""

    def __init__(self, gate, msg, where=(), wall=None):
        super().__init__(msg)
        self.gate = gate
        self.where = [tuple(map(float, w)) for w in where]
        self.wall = wall                                 # the walk gate's barrier (rise, was, run, reach), if any

    def plain(self) -> str:
        """The refusal for someone reading a card, not a log (the message keeps the verb's full text)."""
        if self.gate == "walk" and self.wall:
            w = self.wall
            return (f"it would leave a wall the party cannot climb back up: one edge would rise {w['rise']:g}u over "
                    f"{w['run']:g}u of ground, and the party climbs about {w['reach']:.1f}u a step. Use a smaller "
                    "amount, a wider radius or a softer edge")
        if self.gate == "stitch":
            return "it would tear the ground from a seam it should hold (a kit bug: nothing was written)"
        return str(self)


def _walk_gate(ter, pre_y, blk, summary, *, allow_steep: bool):
    """THE ONE-WAY WALL GATE + THE FLANK WARNING (audit rec 9 step 4 -- reshape wrote
    displaced stock land with no check of any kind). Judged on every edge of a triangle the edit moved, against the
    same edge before the edit:

    * REFUSE (unless ``allow_steep``) an edge the edit turned into a CLIMB BARRIER (:func:`_climb_barrier`) on a
      triangle the walker may enter (its topograph in ``placement.WALK_OK``; on canopy his reach is the walk ray's
      less :data:`CANOPY_SINK`). Such a face is a ONE-WAY WALL: walkable down (any drop is legal), unclimbable up --
      a crater with such walls is a soft-lock pit. An edge that was already a barrier (a town wall, a cliff) or lies
      on a tile the walker cannot enter anyway (topograph 49 rock) is not the edit's doing. TERRAIN STUDY DEFECT 23:
      the gate used to refuse any touched edge over the slope ceiling, and those pre-existing slopes were 98.9% of
      its refusals. Over 2,400 random +-4 r8-24 land edits through this code it refused 1,218; this rule refuses 0,
      and on steep sculpts it still refuses 36 of 360 with a median 2.19u past the climb limit
      (``gap_disc4_edit_reach/d23_wallgate_rules.py``).
    * WARN: an edge the edit made steeper than ``interior.MAX_FLANK`` (28.6 deg, the measured lowland-grass p99) --
      the LOOK ceiling; the ground texture stretches. Look is the owner's call, so it reports, never refuses.

    Not modelled: vehicles (their own topograph masks and speeds). Skips meshes without position channels (the
    hermetic orchestration tests stub them)."""
    from .interior import MAX_FLANK
    from .placement import WALK_RAY_START, WALK_OK
    from .extract import CH_POS, decode_id
    ca = getattr(ter, "chan_arrays", None)
    tris = getattr(ter, "tris", None)
    if not isinstance(ca, dict) or CH_POS not in ca or not tris:
        return
    pos = ca[CH_POS]
    moved = {i for i, v in enumerate(pos) if v[1] != pre_y[i]}
    if not moved:
        return
    tan = getattr(ter, "tangents", None)
    steep_t, steep_at, wall = 0.0, None, None        # the steepest edge the edit steepened; the worst new barrier
    for tri in tris:
        if not (moved & {tri[0], tri[1], tri[2]}):
            continue
        topo = decode_id(int(round(tan[tri[0]][0])))["topograph"] if tan else 0
        reach = WALK_RAY_START - CANOPY_SINK if topo in CANOPY_TOPOS else WALK_RAY_START
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            va, vb = pos[a], pos[b]
            rise, rise0 = abs(vb[1] - va[1]), abs(pre_y[b] - pre_y[a])
            run = math.hypot(vb[0] - va[0], vb[2] - va[2])
            if rise <= rise0:
                continue                             # the edit did not steepen this edge
            t = rise / run if run > 1e-9 else float("inf")
            if t > steep_t:
                steep_t, steep_at = t, (round(va[0], 1), round(va[2], 1))
            if topo in WALK_OK and _climb_barrier(rise, run, reach) and not _climb_barrier(rise0, run, reach):
                if wall is None or rise > wall["rise"]:
                    wall = {"rise": round(rise, 3), "was": round(rise0, 3), "run": round(run, 3), "reach": reach,
                            "topograph": topo, "at": (round(va[0], 1), round(va[2], 1))}
    deg = math.degrees(math.atan(steep_t)) if steep_t != float("inf") else 90.0
    entry = {"max_slope_deg": round(deg, 1), "at": steep_at, "flank_warn": deg > MAX_FLANK,
             "one_way_wall": wall is not None, "barrier": wall}
    summary.setdefault("walkability", {})[str(list(blk))] = entry
    if wall is not None and not allow_steep:
        raise ReshapeRefused(
            "walk",
            f"ONE-WAY WALL in block {blk}: at ~{wall['at']} the edit raises an edge's rise from {wall['was']:g}u to "
            f"{wall['rise']:g}u over {wall['run']:g}u on walkable ground (topograph {wall['topograph']}). The walker "
            f"climbs at most {wall['reach']:g}u per 0.4375u step (~79.4 deg on a longer edge). Descendable, "
            "UNCLIMBABLE: a pit with such walls soft-locks the player. Pass allow_steep/--allow-steep if the sculpt "
            "is deliberately impassable terrain.",
            where=[(wall["at"][0] + 64.0 * blk[0], wall["at"][1] - 64.0 * blk[1])],   # block-local -> world
            wall=wall)


def stitch_partners(blocks, mod_folder: str, *, disc: int = 1, lod: str = "0_1", game=None,
                    fresh: bool = False) -> list:
    """Every non-Terrain part mesh of ``blocks`` (:data:`ff9mapkit.world.mesh.STITCH_PARTNER_PARTS`) -- the mod
    folder's deployed override when there is one (unless ``fresh``), else stock -- as ``[(name, bm, world_origin)]``:
    what a Terrain edit there is stitched to. A Terrain edit's block range already holds every partner vertex it can
    reach (a vertex the field moves lies within the radius, so its partner's block does too). Not modelled: the
    un-overridden parts a ``Donor.txt`` prefab lends its cell (kit carries blank the parts they do not carry)."""
    from ..config import ConfigError
    from . import extract as X, mesh as M
    from .entrance import read_block_stacked
    from .placement import canonical_part
    out = []
    for (bx, by) in blocks:
        for p in M.STITCH_PARTNER_PARTS:
            try:
                bm = read_block_stacked(mod_folder, bx, by, disc=disc, lod=lod, part=p, game=game, missing_ok=True,
                                        fresh=fresh)
            except ConfigError:                    # no install resolves (a hermetic run): nothing stock to read
                return out
            if bm is not None and getattr(bm, "verts", None):
                out.append((f"Block[{bx}][{by}] {canonical_part(p) or p}", bm, X.block_world_origin(bx, by)))
    return out


#: on a switchable cell these partner parts render in form 1 only (WMWorld.LoadBlock, WMWorld.cs:588-657) -- and at the
#: Water Shrine cell its seas too -- so a form-2 Terrain edit is not stitched to them
_FORM1_ONLY_PARTNERS = ("object", "volcanocrater", "volcanolava")
#: the form-2 parts: stock keeps them under 0_2 by their base name (forms lane F9); an override uses the child name
_FORM2_PARTS = {"object": "Object2", "volcanocrater": "VolcanoCrater2", "volcanolava": "VolcanoLava2"}
_WATER_SHRINE_FORM2 = {"sea3": "Sea3_2", "sea4": "Sea4_2", "sea5": "Sea5_2"}


def _mod_root(mod_folder: str, game=None):
    """The mod folder's root, or ``None`` when no install resolves (a hermetic run)."""
    from .. import config
    try:
        return config.find_mod_root(config.find_game_path(game), mod_folder)
    except config.ConfigError:
        return None


def form2_part(mod_folder: str, bx: int, by: int, base: str, child: str, *, disc: int = 1, game=None,
               fresh: bool = False, deployed_only: bool = False):
    """A switchable cell's FORM-2 part: the mod folder's deployed ``child`` override (``Terrain2``/``Object2``/...,
    under ``0_1``: the s34 key hard-codes it, forms lane F13) unless ``fresh``, else stock ``base`` under ``0_2``,
    where the prefabs keep form 2 (``deployed_only``: never stock -- a custom form cell has none). ``None`` when the
    cell has neither (or no install resolves)."""
    from ..config import ConfigError
    from . import extract as X, mesh as M
    if not fresh:
        dep = M.deployed_override(mod_folder, bx, by, disc=disc, lod="0_1", part=child, game=game)
        if dep is not None:
            return M.blockmesh_from_ff9mesh(dep, disc=disc, x=bx, y=by, lod="0_1", part=child)
    if deployed_only:
        return None
    try:
        bm = X.read_block(bx, by, disc=disc, lod="0_2", part=base, game=game)
    except (ValueError, FileNotFoundError, ConfigError):
        return None
    return dataclasses.replace(bm, name=f"Block[{bx}][{by}] {child}")


def form2_partners(place_cells, other_blocks, mod_folder: str, *, disc: int = 1, game=None,
                   fresh: bool = False, custom: bool = False) -> list:
    """What a FORM-2 Terrain edit is stitched to, as ``[(name, bm, world_origin)]`` (:func:`stitch_partners`' shape).
    On the place's own cells: the parts that render in form 2 -- the shared beach/river/sea parts (stacked, ``0_1``)
    and the form-2 Object, volcano and (at the Water Shrine) seas -- never the form-1 ones. On a ``custom`` form cell
    (engine s92) every part renders in both forms (its form-1 Object stays), unless a deployed ``Object2`` replaces the
    Object. On every ``other_blocks`` cell, which a form-2 edit does not move: all of its parts, its Terrain included,
    so the edit meets that cell's ground at their shared border instead of tearing from it while the place is
    switched."""
    from ..config import ConfigError
    from . import extract as X, mesh as M
    from .entrance import read_block_stacked
    from .forms import WATER_SHRINE_CELL
    from .placement import canonical_part
    out = []
    try:
        for (bx, by) in place_cells:
            o = X.block_world_origin(bx, by)
            if custom:
                obj2 = form2_part(mod_folder, bx, by, "object", "Object2", disc=disc, game=game, fresh=fresh,
                                  deployed_only=True)
                out += [row for row in stitch_partners([(bx, by)], mod_folder, disc=disc, game=game, fresh=fresh)
                        if obj2 is None or not row[0].endswith(" Object")]
                if obj2 is not None and getattr(obj2, "verts", None):
                    out.append((f"Block[{bx}][{by}] Object2", obj2, o))
                continue
            shrine = (bx, by) == WATER_SHRINE_CELL
            for p in M.STITCH_PARTNER_PARTS:
                if p in _FORM1_ONLY_PARTNERS or (shrine and p in _WATER_SHRINE_FORM2):
                    continue
                bm = read_block_stacked(mod_folder, bx, by, disc=disc, part=p, game=game, missing_ok=True,
                                        fresh=fresh)
                if bm is not None and getattr(bm, "verts", None):
                    out.append((f"Block[{bx}][{by}] {canonical_part(p) or p}", bm, o))
            for base, child in {**_FORM2_PARTS, **(_WATER_SHRINE_FORM2 if shrine else {})}.items():
                bm = form2_part(mod_folder, bx, by, base, child, disc=disc, game=game, fresh=fresh)
                if bm is not None and getattr(bm, "verts", None):
                    out.append((f"Block[{bx}][{by}] {child}", bm, o))
        for (bx, by) in other_blocks:
            out += stitch_partners([(bx, by)], mod_folder, disc=disc, game=game, fresh=fresh)
            ter = read_block_stacked(mod_folder, bx, by, disc=disc, part="terrain", game=game, missing_ok=True,
                                     fresh=fresh)
            if ter is not None and getattr(ter, "verts", None):
                out.append((f"Block[{bx}][{by}] Terrain", ter, X.block_world_origin(bx, by)))
    except ConfigError:                                 # no install resolves (a hermetic run): nothing stock to read
        pass
    return out


def _reaches(blk, at, seg, radius: float) -> bool:
    """Does the edit's field reach block ``blk`` (its 64u footprint within ``radius`` of the shape)?"""
    bx, by = blk
    x0, x1, z0, z1 = bx * BLOCK, (bx + 1) * BLOCK, -(by + 1) * BLOCK, -by * BLOCK

    def dist(px, pz):
        return math.hypot(max(x0 - px, 0.0, px - x1), max(z0 - pz, 0.0, pz - z1))
    if seg is None:
        return dist(*at) < radius
    (ax, az), (bx_, bz) = seg
    n = max(1, int(math.hypot(bx_ - ax, bz - az)))
    return any(dist(ax + (bx_ - ax) * i / n, az + (bz - az) * i / n) < radius for i in range(n + 1))


def _form2_disc4(place: str, written, *, rtarget: int, skip_mirror, replay, custom_cells=None, mod_root=None,
                 arms: bool = False, log=print):
    """A form-2 edit's post-step, in place of :func:`ff9mapkit.world.discmirror.auto_mirror`'s copy. That copy gates on
    the cell's form-1 parts, but disc 4's form-2 ground differs from disc 1's on 5 of 20 cells (forms lane F11), so a
    form-2 edit is never copied: where disc 4 switches the place too (Mognet Central, Chocobo's Paradise: a story flag
    on every disc) the edit is REPLAYED on disc 4's own form-2 ground; a disc-1 place never shows its form 2 on disc 4
    by default, so nothing is done there and the log says so. ``custom_cells`` (engine s92): replayed on disc 4 when
    every one of them is armed there too (its own Disc4 Form.txt), else left alone -- unless ``arms`` (the edit was
    given ``when``): then the replay arms disc 4's cells itself, so a story change made on disc 1 holds on disc 4."""
    from . import discmirror as DM, forms as FM
    if skip_mirror == DM.REPLAY:
        return None
    for line in FM.note_lines(FM.form_hits(written)):
        log(line)
    if skip_mirror:
        log("disc-4 mirror: skipped (--skip-mirror)")
        return None
    if rtarget != 1:
        return None
    if custom_cells is not None:
        missing = [] if arms else [c for c in custom_cells
                                   if mod_root is None or FM.custom_condition(mod_root, 4, *c) is None]
        if arms:
            log("disc-4 mirror: the story change holds on disc 4 too -- ARMING and REPLAYING it on disc 4's own "
                "ground")
            try:
                replay(4)
            except ValueError as e:
                log(f"  !! NOT MIRRORED: the replay on Disc4 refused ({str(e).splitlines()[0][:200]}) -- on disc 4 "
                    f"these cells do not switch")
                return {"replay": {"refused": str(e)}}
            return {"replay": {"disc": 4, "arms": True}}
        if missing:
            log(f"disc-4 mirror: not done -- {missing} are not armed on disc 4 (world-forms --arm X Y --when ... "
                f"--disc 4 to make them switch there too, then re-run this edit with --disc 4)")
            return {"skipped": "not armed on disc 4"}
        log("disc-4 mirror: these cells are armed on disc 4 too -- REPLAYING the edit on disc 4's own ground")
        try:
            replay(4)
        except ValueError as e:
            log(f"  !! NOT MIRRORED: the replay on Disc4 refused ({str(e).splitlines()[0][:200]})")
            return {"replay": {"refused": str(e)}}
        return {"replay": {"disc": 4}}
    if place not in FM.FLAG_PLACES:
        log(f"disc-4 mirror: not needed -- {place} switches on disc 1 only by default, so disc 4 never shows this "
            f"form (re-run with --disc 4 to edit disc 4's own form 2 anyway)")
        return {"skipped": "a disc-1 place"}
    log(f"disc-4 mirror: {place} switches on disc 4 too -- REPLAYING the edit on disc 4's own form-2 ground")
    try:
        replay(4)
    except ValueError as e:
        log(f"  !! NOT MIRRORED: the replay on Disc4 refused ({str(e).splitlines()[0][:200]}) -- disc 4 keeps its "
            f"own form 2 there, without this edit")
        return {"replay": {"refused": str(e)}}
    return {"replay": {"disc": 4}}


def reshape(mod_folder: str, *, radius: float, at=None, seg=None, amount: float | None = None,
            flatten: bool = False, height: float | None = None, disc: int = 1, falloff: str = "smooth",
            game=None, dry_run: bool = False, skip_mirror: bool = False,
            target_disc: int | None = None, allow_steep: bool = False, fresh: bool = False,
            allow_overwrite: bool = False, seam_taper: float | None = None,
            allow_entrances: bool = False, form: int = 1, when: str | None = None) -> dict:
    """Reshape overworld terrain within ``radius`` world units, across every block it touches. Exactly one SHAPE:
    ``at=(x, z)`` (a radial hill/crater/plateau) or ``seg=((x0,z0),(x1,z1))`` (a ridge/valley). Exactly one OP:
    ``amount`` (signed: ``+`` raise, ``-`` lower) or ``flatten=True`` (level toward ``height``, default the local mean).
    Returns a summary; deploys a Terrain override per touched land block (unless ``dry_run``), then auto-mirrors
    the written overrides to Disc4 (THE DISC-4 GAP; pass ``skip_mirror=True`` to opt out). Apply via the world-scene reload (no relaunch).

    THE STACKED READ (terrain study defect 3). Each block is read from the mod folder's deployed Terrain override
    when there is one, else from stock, so the reshape composes with what is there: a kit island, a prior hill, an
    entrance's trigger tiles. It used to read pristine stock on a real disc, so it silently erased every earlier
    edit of the block and killed entrances (their ``.eb`` trigger left with no tile). The cost: re-running the same
    reshape COMPOUNDS on its last pass. ``summary["stacked_on"]`` names the overrides read. ``fresh=True`` re-reads
    pristine stock instead (the old behaviour, for re-doing a reshape from scratch); it names what it discards and
    refuses to erase kit entrance tiles unless ``allow_overwrite`` (:func:`ff9mapkit.world.mesh.fresh_reset_gate`).

    THE STITCH PINS (terrain study defect 5). Only Terrain is written, so every Terrain vertex shared with another
    part (sea, beach, river, Object, volcano; this block or a neighbour, :func:`stitch_partners`) is held in place:
    the land bends to meet the seam instead of tearing away from it. Before, a +3 reshape at a beach left a 3u slit
    and a one-way wall (in-game proven), and a random r16 edit tore some seam 46-50% of the time. The water stays at
    its level and Objects stay rigid (the ROCK RIGID law the mountain carry proved). ``summary["pinned"]`` counts the
    held vertices the field reached; the one-way-wall gate then judges the slope the pins leave. THE STITCH GATE
    (:func:`ff9mapkit.world.mesh.stitch_gate`) checks every weld before anything is written, and refuses on any tear.
    A flatten with no ``height`` uses ONE mean over every block (per-block means pulled shared borders apart).

    THE ENTRANCE GUARD (terrain study defect 6; :func:`ff9mapkit.world.mesh.entrance_guard`). A deform only moves
    vertices, so it never drops an entrance tile, and moving the ground under an entrance is safe in game (the world
    load casts the player down from the sky, terrain study round 3). ``summary["entrances"]`` reports the entrance
    tiles each block's edit moved; ``allow_entrances`` is accepted for the refusal the guard keeps (a dropped tile).

    THE READ/WRITE DISC SPLIT. ``disc`` is the READ disc and must stay 1 or 4 -- ``extract`` has no other
    stock bundle tree. ``target_disc`` is purely where the result is DEPLOYED (a synthetic world's override
    namespace; engine patch s74). **When they differ the READ also moves**: a synthetic world has no pristine
    tree, so its land exists ONLY as an already-deployed override there, a block with none is skipped as sea,
    and ``fresh`` has no stock to reset to.

    FORM 2 (terrain study defect 19). On the 26 cells that switch with a story place (:mod:`ff9mapkit.world.forms`)
    the default edit is of form 1, the ``Terrain`` the cell shows until its place switches; the moment it does, stock
    ``Terrain2`` comes back and the edit is gone (in-game proven, RESULTS section 20). ``form=2`` edits that
    alternate ground instead: each of the place's cells within reach reads its deployed ``Terrain2`` (else stock form
    2, ``0_2``) and writes ``Terrain2``. The pins follow the form: on the place's cells, the parts form 2 renders (the
    shared water, the form-2 Object), never the form-1 Object; every other cell in range is not moved and is held at
    its border, Terrain included. One place per edit (two switch independently, so an edit across them would tear
    whenever one had switched and the other had not), and only on disc 1 or 4. Disc 4: see :func:`_form2_disc4`.
    Run the same edit with ``form=1`` and ``form=2`` to make it in both forms.

    STORY TERRAIN IN ONE CALL (``when``, editor rung C28; engine patch s92). With ``form=2``, ``when`` (an NCalc
    condition, :func:`ff9mapkit.world.forms.check_condition`) makes every cell the edit reaches that does not switch
    yet switch on it: the edit is judged as if they were armed, and after every gate has passed each block it wrote
    gets its ``Form.txt`` (``summary["arms"]`` names the ones that had none; a dry run writes nothing and names them
    too). A cell armed already must hold the same condition, and a cell of a stock place refuses the edit (it switches
    with that place). The disc-4 replay arms disc 4's cells the same way, so the change holds on both discs."""
    from . import extract as X, mesh as M
    if (at is None) == (seg is None):
        raise ValueError("give exactly one shape: at=(x,z) OR seg=((x0,z0),(x1,z1))")
    if not flatten and amount is None:
        raise ValueError("give an op: amount=<signed> (raise/lower) OR flatten=True")
    if seg is not None and flatten:
        raise ValueError("flatten is radial (use at=), not a ridge op")
    if seg is not None:
        (ax, az), (bx_, bz) = seg
        minx, maxx, minz, maxz = min(ax, bx_), max(ax, bx_), min(az, bz), max(az, bz)
    else:
        minx = maxx = at[0]; minz = maxz = at[1]
    bx0, bx1, by0, by1 = _block_index_range(minx - radius, maxx + radius, minz - radius, maxz + radius)
    op = "flatten" if flatten else ("raise" if amount >= 0 else "lower") if seg is None else \
        ("ridge+" if amount >= 0 else "ridge-")
    rtarget = disc if target_disc is None else int(target_disc)
    if fresh and rtarget != disc:
        raise ValueError("fresh re-reads pristine stock, and a synthetic world (target_disc) has none")
    summary = {"op": op, "radius": radius, "dry_run": dry_run, "disc": disc, "target_disc": rtarget,
               "blocks": [], "skipped_sea": [], "off_grid": [], "stacked_on": []}
    in_grid = [(bx, by) for bx in range(bx0, bx1 + 1) for by in range(by0, by1 + 1)
               if 0 <= bx < GRID_X and 0 <= by < GRID_Y]
    if form not in (1, 2):
        raise ValueError("form must be 1 (the ground a cell shows until its place switches) or 2 (the alternate)")
    if when is not None:
        from .forms import check_condition
        if form != 2:
            raise ValueError("--when makes the cells a FORM-2 edit reaches switch with the story: give --form 2 too")
        when = check_condition(when)
    place, place_cells, custom, mod_root = None, set(), False, None
    if form == 2:                                                   # FORM 2: one place's cells, the rest held
        from .forms import SWITCHABLE, custom_condition
        if rtarget != disc:
            raise ValueError("form 2: a Path D namespace switches a cell's form only in CLONE mode -- edit form 2 "
                             "on disc 1 or 4")
        mod_root = _mod_root(mod_folder, game)
        if when is not None and mod_root is None:
            raise ValueError("--when writes each cell's Form.txt into the mod folder, and it could not be found")

        def group(b):                       # what a cell switches with: its place, or its own Form.txt (engine s92)
            if b in SWITCHABLE:
                return SWITCHABLE[b]
            cond = custom_condition(mod_root, rtarget, *b) if mod_root is not None else None
            if cond is None and when is not None:
                cond = when                 # not armed yet: --when arms it with this edit
            return f"Form.txt: {cond}" if cond else None
        places = sorted({g for b in in_grid if _reaches(b, at, seg, radius) and (g := group(b))})
        if not places:
            raise ValueError("form 2 edits the alternate ground of a cell that switches with the story, and no such "
                             "cell is within the radius: `world-forms` lists the 26 stock ones, and "
                             "`world-forms --arm X Y --when <condition>` makes any other cell one (engine s92)")
        if len(places) > 1:
            raise ValueError(f"form 2: the radius reaches cells that switch independently, on different conditions "
                             f"({places}) -- an edit across them would tear whenever one had switched and the other "
                             f"had not. Shrink the radius or move the centre onto one group's cells.")
        place = places[0]
        if when is not None and place != f"Form.txt: {when}":
            raise ValueError(
                f"--when makes cells switch on {when!r}, and the disc reaches only cells that switch on something "
                f"else ({place}): " + ("a stock place's cells switch with that place -- edit its alternate ground "
                                       "with --form 2 alone" if not place.startswith("Form.txt: ") else
                                       "give the condition they hold, or move the disc off them"))
        place_cells = {b for b in in_grid if group(b) == place}
        custom = place.startswith("Form.txt: ")
        if custom:
            place = f"custom cell(s) {sorted(place_cells)} ({place})"
        summary.update(form=2, place=place, custom=custom)
    if fresh:                                                       # before any write: name the discards
        summary.update(M.fresh_reset_gate(sorted(place_cells) if form == 2 else in_grid, mod_folder, disc=disc,
                                          game=game, parts=("Terrain2",) if form == 2 else ("Terrain",),
                                          allow_overwrite=allow_overwrite))
    from .entrance import read_block_stacked
    from .extract import CH_POS as _CP
    write_part = "Terrain2" if form == 2 else "Terrain"
    # read every block (and the parts its Terrain is stitched to) BEFORE deforming any: the stitch pins, the shared
    # flatten height and both gates need the whole edit, and a refusal must come before the first write
    ters = []
    for bx in range(bx0, bx1 + 1):
        for by in range(by0, by1 + 1):
            if not (0 <= bx < GRID_X and 0 <= by < GRID_Y):
                # THE SEAM NOTE (audit rec 12): this used to be a bare continue -- a reshape
                # within radius of the world seam silently did not touch the toroidal far
                # side, leaving a cross-seam crack with no report anywhere.
                summary["off_grid"].append([bx, by])
                continue
            # stacked (a synthetic namespace's land IS its deployed override); fresh = pristine stock
            if form == 2:
                if (bx, by) not in place_cells:
                    continue                                        # not this place's: held, a partner below
                if custom:                  # no stock form 2: the engine copies the form-1 ground (s92)
                    ter = None if fresh else form2_part(mod_folder, bx, by, "terrain", "Terrain2", disc=rtarget,
                                                        game=game, deployed_only=True)
                    if ter is None:
                        base = read_block_stacked(mod_folder, bx, by, disc=rtarget, part="terrain", game=game,
                                                  missing_ok=True, fresh=fresh)
                        ter = None if base is None else dataclasses.replace(base, name=f"Block[{bx}][{by}] Terrain2")
                else:
                    ter = form2_part(mod_folder, bx, by, "terrain", "Terrain2", disc=rtarget, game=game, fresh=fresh)
            else:
                ter = read_block_stacked(mod_folder, bx, by, disc=rtarget, part="terrain", game=game,
                                         missing_ok=True, fresh=fresh)
            if ter is None:
                summary["skipped_sea"].append([bx, by]); continue          # sea / no terrain mesh
            if not fresh:
                dep = M.deployed_override(mod_folder, bx, by, disc=rtarget, part=write_part, game=game)
                if dep is not None:
                    summary["stacked_on"].append(str(dep))
            ters.append((bx, by, ter, X.block_world_origin(bx, by)))
    # THE STITCH PINS (defect 5): every Terrain vertex shared with another part -- sea, beach, river, Object, volcano,
    # in this block or a neighbour -- stays put, so the edit never opens a slit or a one-way wall at a seam
    if form == 2:
        partners = form2_partners(sorted(place_cells), [b for b in in_grid if b not in place_cells], mod_folder,
                                  disc=rtarget, game=game, fresh=fresh, custom=custom)
    else:
        partners = stitch_partners(in_grid, mod_folder, disc=rtarget, game=game, fresh=fresh)
    taper = SEAM_TAPER if seam_taper is None else float(seam_taper)
    pins = M.stitch_pins(partners, [(t, wo) for _x, _y, t, wo in ters if getattr(t, "verts", None)], taper=taper)
    if flatten and height is None:                                  # ONE target for every block, or their border tears
        height = M.mean_height([(t, wo) for _x, _y, t, wo in ters if getattr(t, "verts", None)],
                               center=at, radius=radius)
        summary["flatten_height"] = round(height, 4)
    stats, built, rows, tiles = {}, [], [], []
    for bx, by, ter, wo in ters:
        _ca = getattr(ter, "chan_arrays", None)
        pre_y = [v[1] for v in _ca[_CP]] if isinstance(_ca, dict) and _CP in _ca else []
        pre = M.world_positions(ter, wo) if getattr(ter, "verts", None) else None
        if flatten:
            moved = M.flatten_region(ter, radius=radius, center=at, height=height, falloff=falloff, world_origin=wo,
                                     pinned=pins, stats=stats)
        elif seg is not None:
            moved = M.deform_ridge(ter, p0=seg[0], p1=seg[1], amount=amount, radius=radius, falloff=falloff,
                                   world_origin=wo, pinned=pins, stats=stats)
        else:
            moved = M.deform_radial(ter, amount=amount, radius=radius, center=at, falloff=falloff, world_origin=wo,
                                    pinned=pins, stats=stats)
        if pre is not None:
            post = M.world_positions(ter, wo)
            rows.append((getattr(ter, "name", f"Block[{bx}][{by}] Terrain"), pre, post))
            if getattr(ter, "tris", None):
                tiles.append(((bx, by), M.bm_tiles(ter, pre, post)))
        if not moved:
            continue
        _walk_gate(ter, pre_y, (bx, by), summary, allow_steep=allow_steep)
        built.append((bx, by, ter, moved))
    # THE ENTRANCE GUARD (defect 6), before the first write: the entrance tiles this edit moved, per block
    summary["entrances"] = M.entrance_guard(tiles, allow=allow_entrances)
    gate = M.stitch_gate(rows + [(n, pos, pos) for n, pos in
                                 ((n, M.world_positions(bm, o)) for n, bm, o in partners)])
    summary["stitch"] = {k: gate[k] for k in ("welds", "torn", "max_sep", "by_mesh")}
    summary["pinned"] = stats.get("held", 0)
    if gate["torn"]:
        raise ReshapeRefused("stitch",
                             f"STITCH GATE: this reshape would tear {gate['torn']} weld(s) (max {gate['max_sep']}u): "
                             f"{gate['sample'][:3]}. Every weld should be pinned or move as one -- this is a kit "
                             f"bug, nothing was written.")
    written = []
    for bx, by, ter, moved in built:
        if not dry_run:
            written.append(M.deploy_override(ter, mod_folder=mod_folder, game=game, part=write_part, disc=rtarget))
        summary["blocks"].append({"block": [bx, by], "moved": moved})
    if when is not None:                    # STORY TERRAIN IN ONE CALL: arm what this edit wrote, after every gate
        from .forms import custom_condition, write_condition
        summary["when"] = when
        summary["arms"] = [[bx, by] for bx, by, _t, _m in built if custom_condition(mod_root, rtarget, bx, by) != when]
        if not dry_run:
            for bx, by in summary["arms"]:
                write_condition(mod_root, rtarget, bx, by, when)
    if summary["off_grid"]:
        import warnings
        warnings.warn(
            f"SEAM NOTE: reshape radius reaches {len(summary['off_grid'])} block index(es) "
            f"outside the {GRID_X}x{GRID_Y} grid ({summary['off_grid']}) -- the world is "
            "TOROIDAL there, and this verb does not wrap: the far side of the seam was NOT "
            "reshaped, so a cross-seam edit leaves a step at x=0/1536 or z=0/-1280.")
    if not dry_run and summary["blocks"]:
        from . import discmirror as DM
        replay = None
        if rtarget == disc:
            # THE REPLAY (terrain study O2): where disc 4's real ground differs, the mirror re-runs this same
            # reshape on disc 4 -- its own stock or deployed override, its own seams, every gate -- instead of copying
            # disc-1 bytes there; a flatten keeps the height this run chose
            flat_h = height if height is not None else summary.get("flatten_height")

            def replay(d):
                return reshape(mod_folder, radius=radius, at=at, seg=seg, amount=amount, flatten=flatten,
                               height=flat_h, disc=d, falloff=falloff, game=game, skip_mirror=DM.REPLAY,
                               allow_steep=allow_steep, fresh=fresh, allow_overwrite=allow_overwrite,
                               seam_taper=seam_taper, allow_entrances=allow_entrances, form=form, when=when)
        if form == 2:
            summary["mirror"] = _form2_disc4(place, written, rtarget=rtarget, skip_mirror=skip_mirror, replay=replay,
                                             custom_cells=sorted(tuple(b["block"]) for b in summary["blocks"])
                                             if when is not None else sorted(place_cells) if custom else None,
                                             mod_root=mod_root, arms=when is not None)
        else:
            summary["mirror"] = DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror, replay=replay)
    return summary


_DIRS = [(-1, 0), (1, 0), (0, 1), (0, -1)]


def coast(mod_folder: str, *, cells, donor, disc: int = 1, lod: str = "0_1", game=None,
          dry_run: bool = False, skip_mirror: bool = False, target_disc: int | None = None,
          allow_overwrite: bool = False) -> dict:
    """FAITHFUL coast: reclaim each ``(x, y)`` in ``cells`` as a VERBATIM copy of the real coastal ``donor``=(dx, dy)
    block -- copy the donor's Terrain mesh (real land shape + shore rim + real UVs + walkable topographs) to the cell's
    Terrain override, AND write a ``Donor.txt`` sidecar naming the donor so the engine's per-cell divert loads that
    real coastal block prefab (its animated Beach/Sea/foam sub-meshes render on the cell). Unlike :func:`reclaim` (which
    SYNTHESIZES a stylized grass/sand island), this carries a genuine FF9 coastline -- the north-star "recreate from
    real bytes". A continent is assembled from real coast pieces (:func:`ff9mapkit.world.extract.list_coastal_donors`
    lists them). Requires the CUSTOM engine (per-cell coastal-donor s34). REFUSES a target that already
    holds another deploy's override files (THE MOD-OVERWRITE GATE; ``allow_overwrite=True`` /
    ``--allow-overwrite`` waives it). Auto-mirrors the written overrides to Disc4 (``skip_mirror=True``
    opts out). Apply via the world-scene reload (no relaunch)."""
    import dataclasses
    from . import extract as X, mesh as M
    dx, dy = donor
    cells = [tuple(c) for c in cells]
    for (bx, by) in cells:
        if not (0 <= bx < GRID_X and 0 <= by < GRID_Y):
            raise ValueError(f"cell ({bx},{by}) out of the {GRID_X}x{GRID_Y} overworld grid")
    if not (0 <= dx < GRID_X and 0 <= dy < GRID_Y):
        raise ValueError(f"donor ({dx},{dy}) out of the {GRID_X}x{GRID_Y} overworld grid")
    donor_bm = X.read_block(dx, dy, disc=disc, lod=lod, part="terrain", game=game)   # real coast terrain (raises if not land)
    summary = {"op": "coast", "donor": [dx, dy], "disc": disc, "dry_run": dry_run, "cells": []}
    _ctarget = disc if target_disc is None else int(target_disc)
    # THE MOD-OVERWRITE GATE. A carry writes DONOR bytes -- it reads nothing from the mod tree -- so a
    # target already holding another deploy's override is silently replaced. `_ctarget` (not `disc`) is
    # the WRITE namespace; gating the read disc would look populated and protect nothing (s74).
    M.mod_overwrite_gate(cells, mod_folder, disc=_ctarget, lod=lod, game=game,
                         allow_overwrite=allow_overwrite, what="coast target cell(s)")
    written = []
    for (bx, by) in cells:
        # verts are block-LOCAL (localPosition 0), so relocation is just re-tagging x/y/name; deploy_override +
        # RegisterBlockComponent place it by InitialX/InitialY. The donor's beach/sea come from the prefab (via the sidecar).
        bm = dataclasses.replace(donor_bm, x=bx, y=by, name=f"Block[{bx}][{by}] Terrain")
        if not dry_run:
            # [read/write disc split] the mesh + sidecar FILES land in `_ctarget`; the donor COORDS the sidecar
            # names stay a REAL block, because the engine resolves those against the real prefab tree (s74's
            # TryReadDonorPath takes the two discs separately for exactly this reason).
            written.append(M.deploy_override(bm, mod_folder=mod_folder, game=game, lod=lod,
                                             disc=_ctarget, part="Terrain"))
            written.append(M.deploy_donor_sidecar(dx, dy, mod_folder=mod_folder, disc=_ctarget, x=bx, y=by,
                                                  lod=lod, game=game))
        summary["cells"].append({"cell": [bx, by], "tris": len(bm.tris), "verts": bm.vcount})
    if not dry_run and summary["cells"]:
        from . import discmirror as DM
        DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror)
    return summary


# The (7,17) grey-rock CLIFF-FACE texture vocabulary (byte-derived; see project-ff9-overworld-coast-mosaic): a
# horizontal atlas strip of rock tiles, U = along-shore arc (wraps the strip), V = height up the slope.
_CLIFF_ROCK_U = (0.699, 0.947)      # the rock strip u-span (~4 tiles) -- tiles + wraps along the shore
_CLIFF_ROCK_V = (0.923, 0.893)      # (V at the face BASE Y=0, V at the face TOP) -- V climbs the slope
_CLIFF_FACE_TOPO = 58               # the shore-rim / cliff-face topograph


def _apply_cliff_rock_uvs(bm, *, density: float = 0.0125, outline=None):
    """Override the topo-58 cliff-FACE tris' UVs with the real grey-rock band: U advances with ALONG-SHORE ARC-LENGTH
    at a constant texel ``density`` (per world unit), V = height up the face (base -> 0.923, top -> 0.893). This is the
    measured real-cliff rule (survey of 7808 real wall tris: UV density is tight ~0.0115-0.013 texels/u -- i.e.
    CONSTANT, so U is arc-length-driven, each ~5u wall tri = one ~0.062-wide rock tile tiling around the shore, one
    tile tall). It replaces atan2-ANGLE, which is only arc-length on a CIRCLE (on a rectangle angle barely moves along
    a straight edge then swings fast at a corner -> the rock STRETCHED at corners).

    ``outline`` (a list of ``(x, z)`` around the SHORE, e.g. from :func:`ff9mapkit.world.mesh.blob_cliff_block_mesh`)
    -> U = arc-length along THAT curve (each wall vert takes its nearest outline point's cumulative length). This is the
    faithful path for a SMOOTH organic coast: the curve has no hard corner, so density stays uniform with no warp.
    Without it, U falls back to arc-length around the cell-RECTANGLE perimeter (the old square-island path).

    Single-cell scope: arc-length resets per cell, so a MULTI-cell coast gets one tile-seam at each cell border (the
    along-shore chaining is a later increment); one subtle seam also falls where the loop closes (the length is rarely
    an integer number of tiles) -- both are how real rock cliffs read too."""
    import math
    from .extract import decode_id, CH_UV  # noqa: F401 (CH_UV documents the channel we mutate)
    verts, tans, uv = bm.verts, bm.tangents, bm.chan_arrays[CH_UV]
    face = [tri for tri in bm.tris if decode_id(int(round(tans[tri[0]][0])))["topograph"] == _CLIFF_FACE_TOPO]
    if not face:
        return bm
    face_max = max((verts[k][1] for tri in face for k in tri), default=0.0)
    if face_max <= 1e-3:
        return bm

    if outline:                                                # arc-length along the SMOOTH shore curve
        n = len(outline)
        cum = [0.0] * n
        for i in range(1, n):
            cum[i] = cum[i - 1] + math.hypot(outline[i][0] - outline[i - 1][0], outline[i][1] - outline[i - 1][1])
        perim = cum[-1] + math.hypot(outline[0][0] - outline[-1][0], outline[0][1] - outline[-1][1]) or 1.0

        def shore_s(x, z):                                     # nearest outline vertex's cumulative arc-length
            bi, bd = 0, None
            for i, (ox, oz) in enumerate(outline):
                d = (x - ox) ** 2 + (z - oz) ** 2
                if bd is None or d < bd:
                    bd, bi = d, i
            return cum[bi]
    else:                                                      # arc-length around the cell-RECTANGLE perimeter
        xs = [v[0] for v in verts]; zs = [v[2] for v in verts]
        xmin, xmax, zmin, zmax = min(xs), max(xs), min(zs), max(zs)
        hh, ww = (zmax - zmin), (xmax - xmin)
        perim = 2.0 * (hh + ww) or 1.0

        def shore_s(x, z):                                     # CW around the rectangle (unit rate)
            dW, dE, dN, dS = x - xmin, xmax - x, zmax - z, z - zmin
            m = min(dW, dE, dN, dS)
            if m == dW:
                return zmax - z
            if m == dS:
                return hh + (x - xmin)
            if m == dE:
                return hh + ww + (z - zmin)
            return 2.0 * hh + ww + (xmax - x)

    ub, ut = _CLIFF_ROCK_U
    vb, vt = _CLIFF_ROCK_V
    strip_w = ut - ub
    for tri in face:
        s = [shore_s(verts[k][0], verts[k][2]) for k in tri]
        ref = s[0]
        s = [ref + ((sk - ref + perim / 2.0) % perim) - perim / 2.0 for sk in s]   # unwrap across the loop-close seam
        phase = [sk * density for sk in s]
        base = math.floor(min(phase) / strip_w)                # keep the tri's U window contiguous, tile the rock strip
        # WINDOW-TRANSLATE, not per-vertex clamp: a tri whose U-window straddles the strip's wrap
        # (every strip_w/density ~ 19.8u of shoreline) used to get its far corner PINNED at the strip
        # edge -> a full-height smeared band in-game (user-caught 2026-07-07). Shifting the whole window
        # to fit (<= one tri span ~ 20px) puts the sawtooth wrap on a tri BOUNDARY -- how real cliffs
        # wrap (their U resets between faces).
        off = min(phase) - base * strip_w
        span = max(phase) - min(phase)
        if off + span > strip_w:
            off = max(0.0, strip_w - span)
        for k, ph in zip(tri, phase):
            frac = min(off + (ph - min(phase)), strip_w)
            hy = min(max(verts[k][1] / face_max, 0.0), 1.0)
            uv[k] = [ub + frac, vb + hy * (vt - vb)]
    return bm


# THE RECLAIM FALLBACK DONOR (terrain study C7, defect 18). A reclaim writes no Donor.txt, so the s34 divert loads
# LandDonorPrefab = Block[12][10] of the current disc (WMWorld.cs:1210-1211; on a Path D disc the real asset disc,
# s74). That prefab is NOT plain land: it is an open-ocean ISLET whose Sea1/3/4/5 cover 97.3% of the cell
# (studies/terrain-malleability/consumption/landdonor_water.py). An un-overridden prefab child FREE-RIDES, so that
# water registered as walkmesh under the new land, and a boat sailed UNDER a 6u reclaimed slab (in-game,
# ingame/RESULTS.md section 9). Every reclaim profile fills the whole cell at or above the waterline, so the cell's
# correct sea is NONE (THE SEA4-UNDER-LAND LAW) and these exact children are blanked. Same four on discs 1 and 4
# (consumption census; pinned against the install by tests/test_world_reclaim.py).
LAND_DONOR = (12, 10)
LAND_DONOR_WATER = ("Sea1", "Sea3", "Sea4", "Sea5")


def _check_blankable(bm, cell, profile: str, eps: float = 1e-6) -> None:
    """Refuse a reclaim mesh that would need water inside its own cell. Blanking the donor's water is right only
    while the land covers the whole 64u cell and nothing in it sits below the waterline; a profile that leaves open
    water or sunken ground in the cell needs a CUT sea plane (``island._cut_plane``), not a blank."""
    xs = [v[0] for v in bm.verts]
    zs = [v[2] for v in bm.verts]
    ymin = min(v[1] for v in bm.verts)
    if not (min(xs) <= eps and max(xs) >= 64.0 - eps and min(zs) <= -64.0 + eps and max(zs) >= -eps):
        raise ValueError(f"reclaim cell {cell}: the {profile} mesh does not span the whole cell, so the fallback "
                         f"donor's water cannot simply be blanked")
    if ymin < -eps:
        raise ValueError(f"reclaim cell {cell}: the {profile} mesh dips to y={ymin:.3f}, below the waterline; a "
                         f"reclaimed cell carries no water, so that ground would show the void. Raise --height")


def host_area_for_cells(cells, mod_folder: str, *, disc: int = 1, game=None, band: float = 8.0) -> dict:
    """The AREA of the ground new land in ``cells`` would be walked onto from: the dominant area, by XZ area, of the
    event-free, walkable, non-canopy Terrain within ``band`` u of the cells' outer edges in the neighbouring blocks
    (the deployed override first, else stock). Land that joins a region continues its camera place, battles and
    label, as stock's own regions do (they have no walkable camera seam). ``area`` is ``None`` when nothing walkable
    touches the cells (open sea). Returns ``{"area", "votes": {area: u2}}``."""
    from collections import Counter
    from ..config import ConfigError
    from . import mesh as M
    from .entrance import read_block_stacked
    from .extract import decode_id
    from .placement import WALK_OK
    cells = {tuple(c) for c in cells}
    votes = Counter()
    for (bx, by) in sorted(cells):
        for (dx, dy) in _DIRS:
            nb = (bx + dx, by + dy)
            if nb in cells or not (0 <= nb[0] < GRID_X and 0 <= nb[1] < GRID_Y):
                continue
            try:
                ter = read_block_stacked(mod_folder, nb[0], nb[1], disc=disc, part="terrain", game=game,
                                         missing_ok=True)
            except ConfigError:                    # no install resolves (a hermetic run): no stock ground to join
                ter = None
            if ter is None or not getattr(ter, "verts", None) or ter.tangents is None:
                continue
            # the neighbour's strip along the shared edge, block-local (x 0..64, z 0..-64; by grows southward)
            inside = {(1, 0): lambda x, z: x <= band, (-1, 0): lambda x, z: x >= BLOCK - band,
                      (0, 1): lambda x, z: z >= -band, (0, -1): lambda x, z: z <= -BLOCK + band}[(dx, dy)]
            V = ter.verts
            for t in ter.tris:
                idall = int(round(ter.tangents[t[0]][0]))
                d = decode_id(idall)
                if idall in M.WALK_SKIP_IDS or d["event"] or d["topograph"] not in WALK_OK                         or d["topograph"] in M.CANOPY_TOPOGRAPHS:
                    continue
                a, b, c = V[t[0]], V[t[1]], V[t[2]]
                if not inside((a[0] + b[0] + c[0]) / 3.0, (a[2] + b[2] + c[2]) / 3.0):
                    continue
                votes[d["area"]] += abs((b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])) / 2.0
    if not votes:
        return {"area": None, "votes": {}}
    return {"area": min(votes, key=lambda k: (-votes[k], k)), "votes": {k: round(v, 2) for k, v in votes.items()}}


def minted_area(area, *, host=None) -> dict:
    """THE MINTED-LAND AREA (terrain study policy R1). An explicit ``area`` wins; else the ``host`` vote
    (:func:`host_area_for_cells`) for land that joins a region; else :data:`ff9mapkit.world.mesh.SAFE_ROAD_AREA` for
    land out at open sea. Area 0 -- what every mint used to stamp -- is zone 0: its grass rolled Mist Continent battles
    and read "Gunitas Basin" (the Southern Ring needed a 112-file restamp). Returns the area, its source and its
    :func:`~ff9mapkit.world.mesh.area_effects`."""
    from . import mesh as M
    if area is not None:
        if type(area) is not int or not 0 <= area <= 63:
            raise ValueError(f"area must be an int 0-63, not {area!r}")
        a, src = area, "explicit"
    elif host and host.get("area") is not None:
        a, src = host["area"], "host"
    else:
        a, src = M.SAFE_ROAD_AREA, "open-sea"
    return {"area": a, "source": src, "votes": (host or {}).get("votes", {}), **M.area_effects(a)}


def reclaim(mod_folder: str, *, cells, disc: int = 1, profile: str = "island", topograph: int = 0,
            height: float | None = None, seg: int = 10, beach: float | None = None, grass_topo: int = 0,
            shore_topo: int | None = None, shore_frac: float | None = None, rim_run: float | None = None,
            game=None, dry_run: bool = False, skip_mirror: bool = False,
            target_disc: int | None = None, all_sea_target: bool = False,
            allow_overwrite: bool = False, area: int | None = None) -> dict:
    """RECLAIM ocean cells as walkable LAND -- the Path-D new-continent primitive. Each ``(x, y)`` in ``cells`` (grid
    coords, 0..23 x 0..19) gets a fresh, walkable, textured terrain override so a designated SEA cell renders +
    collides as land. Unlike :func:`reshape` (which displaces a stock terrain mesh and SKIPS sea cells that have none),
    this SYNTHESIZES the mesh, stamps real terrain-atlas UVs (:func:`ff9mapkit.world.palette.apply_palette_uvs`), and
    deploys a ``Block[x][y] Terrain.ff9mesh`` override plus hidden stubs for the fallback donor's water children
    (:data:`LAND_DONOR_WATER`), so no sea free-rides under the land and a boat stops at the cell edge.

    ``profile`` shapes the land:
      * ``"island"`` (default) -- a NATURAL island: a walkable GREEN-GRASS plateau at ``Y=height`` that ramps down to a
        TAN-SAND shore ring at the waterline on every OPEN-WATER edge, so it blends into the sea like a real coast
        instead of a flat slab (:func:`ff9mapkit.world.mesh.island_block_mesh`; grass/sand topographs chosen by sampling
        real atlas pixel colors, not frequency). Water-facing edges are computed
        per cell from the reclaimed set + the real-land set (a cell edge whose neighbour is another reclaimed cell or
        real land gets NO beach -- interior/seam). Per-tri grass/shore topographs are palette-textured individually.
      * ``"cliff"`` -- a CLIFF coast: a rolling walkable land top that drops to the waterline (``Y=0``) via a STEEP
        near-vertical ROCK WALL on each water edge (:func:`ff9mapkit.world.mesh.cliff_block_mesh`), textured with the
        REAL grey-rock band (``_apply_cliff_rock_uvs``: U = along-shore arc wrapping the rock strip, V = height up the
        face). This is the FAITHFUL byte-derived (7,17) cliff (measured 100% of face tris >45deg, median 72deg, ~4u drop
        over ~1.2u run) -- NOT ``island_block_mesh``'s gentle grid-smeared apron (24deg over 9u, the wrong shape) nor a
        topograph palette guess. Cliff defaults (survey of 208 real cliffs): ``height`` 3.2 (~ the interior-land Y you
        stand on: rim med 3.7 but land med 3.1, so a 4u mesa reads too high), ``rim_run`` 1.0 (wall run -> ~73deg). The
        wall is topo 58 (on-foot BLOCKED -- the player stops at the rim); no shallow ladder / foam.
      * ``"flat"`` -- a bare flat slab at ``Y=height`` of one ``topograph`` (0 = plains). Cheapest. The cell carries
        no water, so a lifted slab floats over nothing: open sky shows under any edge beside open sea, which the
        summary's ``warnings`` names (use ``"cliff"`` or ``world-island`` for raised land). ``height=0`` sits flush with
        the surrounding sea (the old height-0 z-fight fit the free-riding donor Sea4, study C7). A negative height is
        refused.

    Requires the CUSTOM engine: the shipped ``s34`` divert routes a sea cell carrying such an override onto a land
    donor prefab (``WorldMeshOverride.HasLandOverride`` gate) instead of ``SeaBlockPrefab`` -- a stock sea cell
    short-circuits before the override can fire, so on stock Memoria this is a no-op.

    THE AREA (terrain study policy R1): the ground is stamped with ``area`` when given; else the area of the walkable
    ground the cells join (:func:`host_area_for_cells`), so a bridge continues its region's camera, battles and label;
    else, out at open sea, the safe road :data:`ff9mapkit.world.mesh.SAFE_ROAD_AREA` (14). Every reclaim used to stamp
    area 0, Mist Continent battles. ``summary["area"]`` reports the choice. REFUSES a target that
    already holds another deploy's override files (THE MOD-OVERWRITE GATE; ``allow_overwrite=True`` /
    ``--allow-overwrite`` waives it). A LONE reclaimed cell is an
    ISLAND (surrounding stock sea non-walkable on foot); build a contiguous BRIDGE of cells from the coast for an
    on-foot-reachable landmass, or reach a lone cell via the debug menu (~)->World->Teleport. Auto-mirrors the written overrides to
    Disc4 (``skip_mirror=True`` opts out). RELAUNCH (or exit+re-enter) to load."""
    from . import mesh as M
    from . import palette as PAL
    from . import extract as X
    cells = [tuple(c) for c in cells]
    for (bx, by) in cells:
        if not (0 <= bx < GRID_X and 0 <= by < GRID_Y):
            raise ValueError(f"cell ({bx},{by}) out of the {GRID_X}x{GRID_Y} overworld grid")
    # per-profile shape defaults. island = gentle SAND beach; cliff = STEEP shore-rim drop to the waterline + the
    # real grey-rock texture on the face (the (7,17) teardown: topo-58 face ~40deg, plateau Y~4, base at Y=0).
    if height is None:
        height = {"island": 6.0, "cliff": 3.2}.get(profile, 0.0)   # cliff 3.2 ~ real interior-land Y (survey: rim med 3.7, land med 3.1)
    if beach is None:
        beach = 6.0 if profile == "cliff" else 22.0        # ramp WIDTH: small = steep (cliff), large = gentle (beach)
    if shore_topo is None:
        shore_topo = 58 if profile == "cliff" else 20      # 58 = shore-rim/cliff (on-foot BLOCKED); 20 = walkable sand
    if shore_frac is None:
        shore_frac = 0.6 if profile == "cliff" else 0.3
    if rim_run is None:
        rim_run = 1.0                                      # cliff wall run (u); atan(height/run): 3.2/1.0 -> ~73deg (real med 72)
    # THE READ/WRITE DISC SPLIT: `disc` is the READ disc (palette + real-land probe); `target` is where the
    # overrides are DEPLOYED. Equal unless a synthetic world (s74) is the target.
    target = disc if target_disc is None else int(target_disc)
    # THE MOD-OVERWRITE GATE. reclaim SYNTHESIZES its mesh and reads nothing from the mod tree, so a
    # cell another deploy already owns is silently replaced. `target` (not `disc`) is the WRITE disc;
    # "0_1" literal because this verb has no lod knob and its deploy_override call takes that default.
    M.mod_overwrite_gate(cells, mod_folder, disc=target, lod="0_1", game=game,
                         allow_overwrite=allow_overwrite, what="reclaim target cell(s)")
    reclaimed = set(cells)
    land = set()
    raised_flat = profile == "flat" and height > 1e-6         # its open-water edges show sky beneath (warned below)
    if (profile in ("island", "cliff") or raised_flat) and not all_sea_target:
        try:                                              # real-land set: a neighbour that is real coast is NOT water
            land = set(X.list_blocks(disc=disc, game=game))
        except Exception:                                 # noqa: BLE001 -- offline/no install -> treat non-reclaimed as water
            land = set()
    # `all_sea_target` leaves `land` empty on purpose: on an all-sea target grid EVERY non-reclaimed neighbour
    # really is water, so probing the unrelated real disc would invent coastline against continents that do not
    # exist there. NOTE the guard is on the flag, NOT on `target != disc` -- an s75 CLONE target has the stock
    # IsSea pattern, so its neighbours' real-land status is exactly right and must still be read.
    host = None if area is not None else host_area_for_cells(cells, mod_folder, disc=target, game=game)
    stamp = minted_area(area, host=host)
    summary = {"op": "reclaim", "profile": profile, "disc": disc, "topograph": topograph,
               "dry_run": dry_run, "cells": [], "blanked": list(LAND_DONOR_WATER), "warnings": [], "area": stamp}
    built = []
    open_edged = []
    for (bx, by) in cells:
        water = [(dx, dy) for (dx, dy) in _DIRS if (bx + dx, by + dy) not in reclaimed
                 and (bx + dx, by + dy) not in land]
        if profile in ("island", "cliff"):
            if profile == "cliff":                         # STEEP rock wall (faithful), not island's gentle apron
                # NOTE: the smooth-blob island (mesh.blob_cliff_block_mesh) is UNWIRED -- a lone cliff-ringed island is
                # un-landable on foot (100% topo-58 shore = no walkable beach, + a partial-cell spawn drops you at water
                # level UNDER the grass). It fills the cell here (the player spawns ON TOP). A LANDABLE curved island =
                # verbatim world-coast (real islands carry a beach). See project-ff9-overworld-coast-mosaic.
                bm = M.cliff_block_mesh(disc=disc, x=bx, y=by, cliff_dirs=water, seg=seg, land_height=height,
                                        rim_run=rim_run, land_topo=grass_topo)
                bm = PAL.apply_palette_uvs(bm, topograph=None, disc=disc, part="terrain", game=game)  # top: grass
                bm = _apply_cliff_rock_uvs(bm)             # arc-length around the cell rectangle
            else:
                bm = M.island_block_mesh(disc=disc, x=bx, y=by, water_dirs=water, seg=seg, height=height,
                                         beach=beach, grass_topo=grass_topo, shore_topo=shore_topo, shore_frac=shore_frac)
                bm = PAL.apply_palette_uvs(bm, topograph=None, disc=disc, part="terrain", game=game)  # per-tri grass/shore
            info = {"cell": [bx, by], "tris": len(bm.tris), "verts": bm.vcount, "water_edges": len(water)}
        else:
            bm = M.flat_block_mesh(disc=disc, x=bx, y=by, seg=seg, topograph=topograph, height=height)
            bm = PAL.apply_palette_uvs(bm, topograph=topograph, disc=disc, part="terrain", game=game)
            info = {"cell": [bx, by], "tris": len(bm.tris), "verts": bm.vcount}
            if raised_flat:
                info["water_edges"] = len(water)
                if water:
                    open_edged.append((bx, by))
        _check_blankable(bm, (bx, by), profile)
        M.stamp_area(bm, stamp["area"])
        built.append(bm)
        summary["cells"].append(info)
    if open_edged:
        # in game (terrain study RESULTS section 14): the slab's open-sea edge shows open sky beneath it, because a
        # reclaimed cell carries no water (defect 18). A bench slab is fine; land meant to be seen should not be flat.
        summary["warnings"].append(
            f"flat slab at height {height:g} has open sea beside cell(s) {', '.join(map(str, open_edged))}: open sky "
            f"shows under its edge, since a reclaimed cell carries no water. For raised land use --profile cliff "
            f"(walled down to the waterline) or world-island (a rounded coast)")
    written = []
    if not dry_run:
        for bm in built:                                   # every cell is built + checked BEFORE the first write
            written.append(M.deploy_override(bm, mod_folder=mod_folder, game=game, disc=target, part="Terrain"))
            for part in LAND_DONOR_WATER:                  # defect 18: no donor water may ride under the land
                stub = M.hidden_block_mesh(name=f"Block[{bm.x}][{bm.y}] {part}", disc=disc, x=bm.x, y=bm.y)
                written.append(M.deploy_override(stub, mod_folder=mod_folder, game=game, disc=target, part=part))
    if not dry_run and summary["cells"]:
        from . import discmirror as DM
        DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror)
    return summary
