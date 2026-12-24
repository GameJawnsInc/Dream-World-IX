"""Inject a field-exit gateway (a region trigger that warps to another field).

Clones the proven field-109 exit-region template (a SetRegion polygon ->
CalculateExitPosition/ExitField -> PreloadField -> FadeFilter -> set FieldEntrance ->
Field(target)), patches its trigger polygon + target field + arrival entrance, appends it
into a free entry slot, and activates it by overwriting a Main_Init ``Wait(2)`` filler with
``InitRegion`` (shift-free).

Zone gotchas (baked into :func:`quad_zone`): the engine's IsInQuad tests the n triangles of
consecutive vertex triplets ``(q[i], q[i+1], q[i+2])``, wrapping round (NOT a fan from q0), so three
collinear points make a dead triangle, and a polygon of 5+ corners leaves its inner polygon dead
(:func:`ff9mapkit.content.doorface.region_contains`). The kit's convex quad with the **last vertex
doubled** (5 points) still covers exactly the quad -- the two triangles through the double are
empty -- though 4 points would too; stock never doubles one. Point order matters: q0->q1 is the
edge the player walks out across (CalculateExitPosition projects him onto it, and a stock door's
facing gate asks him to face that point), so put the front edge first for a natural forward exit.
"""

from __future__ import annotations

import struct

from .. import data
from ..eb import EbScript, edit, opcodes
from . import region as _region

# offsets within the 272-byte region template
REL_PTS, REL_ENTRANCE, REL_FIELD = 13, 263, 269
REL_RANGE = 34              # its Range function: the usercontrol guard, the exit itself, then one RETURN


def quad_zone(corners) -> list:
    """Make a 5-point IsInQuad-safe zone from 4 (x, z) corners (doubles the last vertex)."""
    pts = [tuple(c) for c in corners]
    if len(pts) != 4:
        raise ValueError("quad_zone needs 4 corners")
    return pts + [pts[-1]]


def one_spot_groups(gateways) -> list:
    """The ``[[gateway]]`` rows that stand on ONE spot, as lists of ``(index, row)`` of two or more: the same
    corners, whichever comes first, with or without the doubled last one. Only one row of such a group can ever
    answer (:func:`later_exits` says why, and is the form that works). Never raises on a half-typed zone."""
    spots: dict = {}
    for i, gw in enumerate(gateways if isinstance(gateways, list) else []):
        zone = gw.get("zone") if isinstance(gw, dict) else None
        try:
            key = frozenset((float(p[0]), float(p[1])) for p in zone or [])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if key:
            spots.setdefault(key, []).append((i, gw))
    return [g for g in spots.values() if len(g) > 1]


# --- THE BLOCKED EXIT (``[[gateway]] blocked``) ----------------------------------------------------------
# Stock's own idiom, read off Dali/Field 450's world exit (Region18_Range) and Dali/Village Road 350: the
# exit stays ONE region. Its Range function checks a condition FIRST; while the exit is closed it locks
# control, RunScriptSync's a PLAYER function -- WindowAsync(3, 128, line), turn, Walk to a point just
# outside the region, WaitWindow -- and returns; otherwise it falls through to the ordinary warp. The
# walk-out is what stops the trigger re-firing: the player ends outside the quad, and the Range's
# usercontrol guard skips every frame while the turn-back holds control. The kit's dispatch is the proven
# tread-safe lock (event.locked_dispatch, the jump/ladder shape) -- a tread body cannot block under its own
# lock inline, so the body lives on the player.
BLOCK_TAG_FLOOR = 100       # the player-func band for turn-backs (clear of ladder 17+/jump 40+/platform 56+/
                            # event-lock 60+/object 64+; player.PlayerTagAllocator slides past any taken tag)
BLOCK_WALK_SPEED = 30       # stock Zidane_16: SetWalkSpeed(30) -- a walk, not the controller's run
BLOCK_WINDOW = 3            # stock Zidane_16: WindowAsync(3, 128, ...) -- a bubble on the player
BLOCK_WINDOW_FLAGS = 128
BLOCK_BACK_MARGIN = 90      # how far past the region's back the auto walk-back lands (stock Dali: ~85-95u)
BLOCK_BACK_REACH = 400      # how far further it searches for floor when the first point is off the walkmesh


def turn_back_body(back, text_id: int | None = None) -> bytes:
    """The player function a closed exit RunScriptSync's (stock Zidane_16's shape, minus its MAP-latch
    macro): ``SetWalkSpeed(30); [WindowAsync(3,128,line);] TurnTowardPosition(back); WaitTurn; InitWalk;
    Walk(back); [WaitWindow(3);] return``. Runs in the PLAYER's context, so the walk moves the player and
    the line's bubble sits on him; the window is async so he talks while he turns back, as in stock."""
    bx, bz = int(round(back[0])), int(round(back[1]))
    out = opcodes.set_walk_speed(BLOCK_WALK_SPEED)
    if text_id is not None:
        out += opcodes.window_async(BLOCK_WINDOW, BLOCK_WINDOW_FLAGS, int(text_id))
    out += opcodes.turn_toward_position(bx, bz) + opcodes.wait_turn()
    out += opcodes.init_walk() + opcodes.walk(bx, bz)
    if text_id is not None:
        out += opcodes.wait_window(BLOCK_WINDOW)
    return out + opcodes.RETURN


def blocked_prologue(tag: int, branches) -> bytes:
    """The Range prologue that turns the player back: ``ifnot usercontrol return`` then, per branch (a list
    of condition exprs that must ALL hold -- an empty list = always), ``if (...) { DisableMove;
    RunScriptSync(player, tag); EnableMove; return }``. Prepended in FRONT of every other Range gate, so a
    closed exit never reaches the on-exit writes or the warp. ``b""`` with no branches."""
    branches = list(branches)
    if not branches:
        return b""
    from .event import locked_dispatch          # local: event imports region -> keep this module import-light
    dispatch = locked_dispatch(int(tag)) + opcodes.RETURN
    out = _region.MOVEMENT_GATE
    for conds in branches:
        body = dispatch
        for c in reversed(list(conds)):
            body = _region.if_block(c, body)
        out += body
    return out


BLOCK_BACK_DIRS = 24        # directions the walkmesh-aware search tries round the zone (every 15 degrees)


def _zone_points(zone) -> list:
    pts = []
    for p in zone:
        t = (float(p[0]), float(p[1]))
        if t not in pts:
            pts.append(t)
    return pts


def _path_on_floor(walkmesh, zone, start, end, step: float = 20.0) -> bool:
    """True when the straight walk from ``end`` back toward ``start`` stays on the floor until it re-enters
    the zone -- the stretch the player actually walks (he starts at the zone's edge, wherever he stepped in;
    a zone may overhang the walkmesh, so its own inside is not checked)."""
    from .doorface import region_contains
    dx, dz = start[0] - end[0], start[1] - end[1]
    n = max(1, int((dx * dx + dz * dz) ** 0.5 / step))
    for i in range(n + 1):
        x, z = end[0] + dx * i / n, end[1] + dz * i / n
        if region_contains(x, z, zone):
            return True
        if walkmesh.point_on_walkmesh(round(x), round(z)) is None:
            return False
    return True


BLOCK_BACK_CLEARANCE = 80  # the player's collision radius (scene.cam.COLLISION_RADIUS_W): a target nearer a
                           # wall than this is one his centre can never reach -- the walk would never end


def _ray_exit(pts, cx, cz, dx, dz) -> float:
    """How far a ray from the centre ``(cx, cz)`` along ``(dx, dz)`` runs before it leaves the polygon
    ``pts`` (its farthest crossing with an edge; a convex zone has exactly one)."""
    best = 0.0
    for i in range(len(pts)):
        ax, az = pts[i]
        bx, bz = pts[(i + 1) % len(pts)]
        ex, ez = bx - ax, bz - az
        den = dx * ez - dz * ex
        if abs(den) < 1e-9:
            continue
        t = ((ax - cx) * ez - (az - cz) * ex) / den        # along the ray
        u = ((ax - cx) * dz - (az - cz) * dx) / den        # along the edge
        if t > 0 and -1e-9 <= u <= 1 + 1e-9:
            best = max(best, t)
    return best


def auto_back_point(zone, walkmesh=None, *, margin: int = BLOCK_BACK_MARGIN):
    """Where a closed exit walks the player back to, from the zone (+ the floor when known).

    STRAIGHT BACK is preferred: along the front edge's inward normal (the edge ``q0->q1`` the player walks
    OUT across -- the zone's documented point order), from the zone's centre to ``margin`` units past where
    that ray leaves the zone. That is stock's own shape: Dali/Village Road 350 walks Zidane perpendicular to
    its exit's front edge to ~50u past the zone's back. Without a ``walkmesh`` this geometric point is
    returned unchecked.

    With a walkmesh the point must be on the floor, at least :data:`BLOCK_BACK_CLEARANCE` from a wall (else
    the walk never ends), and a straight walk from the zone. The search tries :data:`BLOCK_BACK_DIRS`
    directions round the centre, each stepped out from ``margin`` to ``margin + BLOCK_BACK_REACH``, and keeps
    the candidate NEAREST the zone, ties broken toward straight back -- so an imported zone in the donor's
    own point order (not front-first) still lands on the room side: an exit zone sits at the floor's border,
    where the room side is the only floor near it. ``None`` when nothing qualifies (the author sets
    ``blocked_back``)."""
    pts = _zone_points(zone)
    if len(pts) < 3:
        return None
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    ex, ez = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
    n = (ex * ex + ez * ez) ** 0.5
    if n < 1e-6:
        return None
    px, pz = -ez / n, ex / n                              # a normal of the front edge...
    mx, mz = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
    if px * (cx - mx) + pz * (cz - mz) < 0:               # ...turned to point INTO the zone (away from the exit)
        px, pz = -px, -pz

    def _at(dx, dz, extra):
        r = _ray_exit(pts, cx, cz, dx, dz) + extra
        return round(cx + dx * r), round(cz + dz * r)

    if walkmesh is None:
        return _at(px, pz, margin)
    import math
    clear = getattr(walkmesh, "distance_to_boundary", None)
    best = None                                       # (extra, -alignment, point)
    for k in range(BLOCK_BACK_DIRS):
        a = math.atan2(pz, px) + 2 * math.pi * k / BLOCK_BACK_DIRS
        dx, dz = math.cos(a), math.sin(a)
        for extra in range(int(margin), int(margin) + BLOCK_BACK_REACH + 1, 20):
            x, z = _at(dx, dz, extra)
            if walkmesh.point_on_walkmesh(x, z) is None:
                continue
            if clear is not None and (clear(x, z) or 0) < BLOCK_BACK_CLEARANCE:
                continue
            if not _path_on_floor(walkmesh, zone, (cx, cz), (x, z)):
                continue
            cand = (extra, -(dx * px + dz * pz), (x, z))
            if best is None or cand[:2] < best[:2]:
                best = cand
            break                                     # the nearest floor point that way; farther is worse
    return None if best is None else best[2]


def inject_turn_back(eb_bytes, tag: int, back, text_id: int | None = None) -> bytes:
    """Add the closed exit's turn-back function (:func:`turn_back_body`) to the player entry at ``tag``."""
    from .ladder import find_player_entry       # local: ladder imports region -> avoid the top-level cycle
    pe = find_player_entry(EbScript.from_bytes(eb_bytes))
    return edit.add_function(eb_bytes, pe, int(tag), turn_back_body(back, text_id))


# --- LATER DESTINATIONS (``[[gateway]] later``) -----------------------------------------------------------
# One door that leads elsewhere once the story has moved. Two regions on one spot under opposite gates cannot
# do it: EventEngine.TreadQuad hands the tread to the FIRST armed region that contains the player and stops,
# and a gate is tested inside the region's own function -- so a shut door still answers, and the one under it
# is never asked. Stock keeps it to one armed region. In 66 region entries the Range itself branches:
# ``ifnot usercontrol return; if (condition) { the whole exit -> A } the whole exit -> B; return``, the exit
# macro written out twice (field 2753 entry 15 on a story bit, 2300 entry 16 on a beat window and a bit). In
# about twenty more places two regions share a zone and Main_Init arms one of them (350: ``if (SC >= 2990)
# InitRegion(21) else InitRegion(20)``), which is settled at load -- so the branch is the form built here: it
# reads the flag when the player walks in, and a flag raised in the room itself turns the door at once.

def exit_code(target: int, entrance: int = 0) -> bytes:
    """One whole exit as the template has it -- the walk-out, the fade, the sounds, the arrival entrance and
    ``Field(target)`` -- without the usercontrol guard in front or the RETURN behind. Every jump inside it is
    relative and lands inside it, so it runs the same wherever it stands in a Range function."""
    tpl = bytearray(data.region_template())
    struct.pack_into("<H", tpl, REL_ENTRANCE, int(entrance))
    struct.pack_into("<H", tpl, REL_FIELD, int(target))
    guard = len(_region.MOVEMENT_GATE)
    if tpl[REL_RANGE:REL_RANGE + guard] != _region.MOVEMENT_GATE or tpl[-1:] != opcodes.RETURN:
        raise ValueError("the exit template is not 'guard, exit, RETURN' where it should be")
    return bytes(tpl[REL_RANGE + guard:-1])


def later_exits(later, on_exit_body: bytes = b"") -> bytes:
    """The Range prologue of a door with later destinations: ``ifnot usercontrol return`` then, per
    destination, ``if (flag) { on-exit writes; the whole exit -> it; return }``. The template's own exit (the
    door's ``to``) stands behind it as the ``else``. ``b""`` with no rows.

    ``later`` = ``[(flag, target, entrance), ...]`` in STORY ORDER, and the last row whose flag is set wins --
    story flags stay set, so by the second change the first one's flag is set as well. They are therefore
    tested last row first. The flags are read BEFORE the door's own on-exit writes, which each branch carries:
    a door that raises the very flag it turns on leads to ``to`` that once, and elsewhere from then on.
    ``flag`` can be several, as a tuple: they must all be set."""
    rows = list(later)
    if not rows:
        return b""
    out = _region.MOVEMENT_GATE
    for flag, target, entrance in reversed(rows):
        body = on_exit_body + exit_code(target, entrance) + opcodes.RETURN
        for f in reversed(flag if isinstance(flag, tuple) else (flag,)):
            body = _region.if_block(_region.cond_truthy(_region.GLOB_BOOL, int(f)), body)
        out += body
    return out


def inject_gateway(eb_bytes, target: int, *, entrance: int = 0, zone, slot: int | None = None,
                   spawn_wait_n: int = 2, spawn_wait_occurrence: int = 0,
                   gate_flag: int | None = None, gate_require_set: bool = True,
                   on_exit_body: bytes = b"", reserve_party_band: bool = False,
                   blocked_body: bytes = b"", later=(), to_gate: bytes = b"") -> bytes:
    """Inject an exit gateway to ``Field(target)`` arriving at ``entrance``. Returns new bytes.

    ``gate_flag`` (a GlobBool index) locks the exit behind a story flag: the region's trigger returns
    early unless the flag is in the required state (``gate_require_set`` True = open when SET, e.g. a
    door that unlocks once a switch flag is set; False = open when CLEAR).

    ``on_exit_body`` (raw ``set_var`` bytes -- e.g. from :func:`ff9mapkit.content.startup.startup_body`)
    ADVANCES story state when the player TAKES this exit: it is prepended to the Range trigger behind a
    ``usercontrol`` guard, so the writes fire only on an actual walk-out (not while the player is puppeted
    through with control disabled) and -- when the exit is also ``gate_flag``-locked -- only when the gate
    passes (the flag gate sits ahead of the writes). The byte sequence runs just before the template's own
    warp path, so the ScenarioCounter / story bits commit to the save-backed gEventGlobal before the
    transition. Empty -> no change (the gateway builds byte-identically to before).

    ``blocked_body`` (:func:`blocked_prologue`) turns the player back while the exit is closed. It goes in
    FRONT of the flag gate, so a closed gate speaks and walks the player out instead of doing nothing.

    ``later`` (``[(flag, target, entrance), ...]``, :func:`later_exits`) = where the door leads instead once a
    story flag is set. It stands BEHIND the flag gate -- a shut door is shut whatever it would lead to -- and in
    front of the on-exit writes, a copy of which goes with each destination. No rows -> byte-identical.

    ``to_gate`` (a prologue that returns, :func:`ff9mapkit.content.region.flag_gate`) shuts the door's own ``target``
    alone: it stands behind the later destinations, which stay open."""
    zone = list(zone)
    if len(zone) != 5:
        raise ValueError("zone must be 5 points (convex quad + doubled last vertex); see quad_zone()")
    tpl = bytearray(data.region_template())
    for i, (x, z) in enumerate(zone):
        struct.pack_into("<hh", tpl, REL_PTS + i * 4, int(x), int(z))
    struct.pack_into("<H", tpl, REL_ENTRANCE, entrance)
    struct.pack_into("<H", tpl, REL_FIELD, target)

    from . import object as _object             # local: object imports region -> avoid the top-level cycle
    out, slot = _object.seat_entry(eb_bytes, bytes(tpl), reserve_party_band=reserve_party_band, slot=slot)
    out = edit.activate(out, opcodes.init_region(slot, 0), spawn_wait_n=spawn_wait_n,
                        spawn_wait_occurrence=spawn_wait_occurrence)
    # Order matters: prepend the on-exit writes first, then the later destinations, then the flag gate, so the
    # final Range reads [flag gate] -> [later destinations] -> [to_gate] -> [usercontrol guard + writes] -> [template
    # warp]. (Each prepend goes to Range's start.)
    if on_exit_body:
        out = _region.prepend_range_gate(out, slot, _region.MOVEMENT_GATE + on_exit_body)
    if to_gate:
        out = _region.prepend_range_gate(out, slot, to_gate)
    later_body = later_exits(later, on_exit_body)
    if later_body:
        out = _region.prepend_range_gate(out, slot, later_body)
    if gate_flag is not None:
        out = _region.prepend_range_gate(out, slot, _region.flag_gate(
            _region.GLOB_BOOL, gate_flag, require_set=gate_require_set))
    if blocked_body:
        out = _region.prepend_range_gate(out, slot, blocked_body)
    return out


def graft_gateway_entry(eb_bytes, entry_bytes, *, retarget=None, slot=None, donor_entry=None,
                        donor_player_entry=None, donor2new=None, player_tag_remap=None):
    """Graft a story-gated door's region entry VERBATIM (preserving its whole conditional state machine), then
    arm it -- the faithful counterpart to :func:`inject_gateway`'s re-synthesis. A real story-gated door
    (``eventscan.scan_gateway_entries`` ``story_gated``) checks GLOB save flags in a complex conditional the
    declarative rebuild can't reproduce; carrying the entry whole keeps that logic, and its GLOB conditions
    then read the ``[startup]``-preset story state (docs/FORK_FIDELITY.md #2b). Mirrors the object carry.

    ``retarget`` maps a real destination field id -> a new id; each ``Field(id)`` literal whose id is in the
    map is patched in place (ids NOT in the map are left as live seams, like the import's live-seam doors).
    ``slot`` defaults to the first free entry. Returns ``(new_bytes, slot)``.

    A PLAYER-CALL door (#3, FORK_FIDELITY.md #2b): a gated door whose walk-through choreography
    ``RunScript``s the player is carried too -- pass ``donor_entry`` (its donor entry index, for self-refs),
    ``donor_player_entry`` (the donor's PC entry index(es) -- a call by entry index aliases to uid 250) and
    ``player_tag_remap`` (donor tag -> grafted fork tag, from the player-func graft); the grafted entry's
    refs are then remapped via :func:`content.object.remap_entry_refs` (the object-carry machinery).
    ``donor2new`` optionally remaps carried-sibling uids the same way. All four omitted = the legacy
    self-contained carry, byte-identical.

    LIMIT: a door-only carry does NOT reconstruct MAP/transient vars the field's *main* logic sets on entry,
    so a door whose firing also depends on those may still mis-evaluate (documented; sibling/shared/party
    ref-bearing gated entries stay uncarried seams -- their refs ARE the field's cutscene logic, verbatim-only)."""
    eb = EbScript.from_bytes(eb_bytes)
    if slot is None:
        slot = eb.first_free_slot()
    out = edit.append_entry(eb_bytes, slot, bytes(entry_bytes))
    if retarget:
        ge = EbScript.from_bytes(out)
        buf = bytearray(out)
        for f in ge.entry(slot).funcs:
            for i in ge.instrs(f):
                if i.op == 0x2B and i.imm(0) in retarget:          # Field(id) -> retarget[id] (2-byte literal @ +2)
                    struct.pack_into("<H", buf, i.off + 2, int(retarget[i.imm(0)]) & 0xFFFF)
        out = bytes(buf)
    if player_tag_remap or donor2new or donor_entry is not None:   # #3: the player-call door's ref remap
        from . import object as _object            # local: object imports region -> avoid the top-level cycle
        out = _object.remap_entry_refs(out, slot, donor_entry if donor_entry is not None else slot,
                                       donor_player_entry, donor2new or {}, player_tag_remap)
    # after_player: creation order IS tick order, and the donor's *player first, doors after* order is
    # load-bearing for the door's RunScriptSync(player)/ExitField handshake -- armed BEFORE the player,
    # a sprint-entered exit walks out at the controller's re-stamped RUN speed (60) instead of the
    # scripted 30 and jams into the walkmesh boundary (in-game diagnosed, field 553 fork).
    return edit.activate(out, opcodes.init_region(slot, 0), after_player=True), slot
