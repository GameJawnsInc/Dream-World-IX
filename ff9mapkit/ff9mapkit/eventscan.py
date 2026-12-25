"""Read authored content back OUT of a real field's compiled ``.eb`` -- the inverse of the
``content/*`` injectors, used by ``import`` to fork a real field WITH its gateways, music,
encounters, and movement tuning (not just its camera/walkmesh/art).

Everything here keys on the exact byte patterns the injectors emit (and that real fields use),
verified against a real field's disassembly (Alexandria/Main Street, field 100):

  * EXIT / gateway -- a region entry (has both ``SetRegion`` 0x29 and ``Field`` 0x2B). The zone is
    the SetRegion polygon (each point packs as x = v & 0xFFFF, z = v>>16, signed i16); the target is
    the ``Field`` operand; the arrival entrance is the value assigned to the field-entrance variable
    (``D8 02``) right before ``Field`` -- i.e. ``05 D8 02 7D <entrance:i16> 2C 7F``.
  * field BGM     -- ``RunSoundCode(0, song)`` (0xC5, sound_code 0 = ff9fldsnd_song_play).
  * encounters    -- ``SetRandomBattles(slot, s1..s4)`` (0x3C) + ``SetRandomBattleFrequency`` (0x57).
  * movement dir  -- ``SetControlDirection(x, y)`` (0x67, TWIST) in Main_Init.

These are unambiguous single-opcode patterns; the lossy/contextual content (NPCs + their dialogue,
arbitrary event triggers, cutscenes) is deliberately NOT scanned -- you author that fresh on the fork.
"""

from __future__ import annotations

import re

from .binutils import u16
from .eb import EbScript
from .eb.model import ENTRY_SLOT_SIZE, ENTRY_TABLE_OFF

FIELD_OP = 0x2B            # Field(target)            -- a field transition (the exit)
WORLDMAP_OP = 0xB6         # WorldMap(loc)            -- leave to the overworld; loc is a WORLD-MAP
                           #                            LOCATION id (e.g. 9000-9012), NOT a field id
SHARED_MENU_WARPS = frozenset(range(2950, 2956))  # chocobo/mognet shared menu warps -- not geography
SETREGION_OP = 0x29        # SetRegion(points)        -- the trigger polygon
INITREGION_OP = 0x08       # InitRegion(slot, uid)    -- arms a region entry
MJPOS_OP = 0xA4            # CalculateExitPosition -- the player projected onto the region's first edge -> SYSVAR 10/11
SET_RANDOM_BATTLES = 0x3C  # SetRandomBattles(slot, s1..s4)
SET_BATTLE_FREQ = 0x57     # SetRandomBattleFrequency(freq)
BATTLE_OP = 0x2A           # Battle(rush, btlId)         -- scripted battle; scene = btlId & 0x7FFF, arg index 1
BATTLE_EX_OP = 0x8C        # BattleEx(rush, group, btlId) -- scripted battle w/ group; scene = btlId, arg index 2
BATTLE_SCENE_MASK = 0x7FFF  # btlId bit 15 = Steiner's state, NOT the scene id (EventEngine.DoEventCode.cs:962)
RUN_SOUND_CODE = 0xC5      # RunSoundCode(code, id); code 0 = song_play (field BGM)
TWIST_OP = 0x67            # SetControlDirection(x, y)
RUN_SCRIPT_SYNC = 0x14     # RunScriptSync(level, uid, tag) -- REQEW: run obj `uid`'s func `tag`, wait
RUN_SCRIPT_ASYNC = 0x10    # RunScriptAsync(level, uid, tag) -- run obj `uid`'s func, don't wait
RUN_SCRIPT = 0x12          # RunScript(level, uid, tag) -- run obj `uid`'s func
DISPATCH_OPS = frozenset((RUN_SCRIPT_SYNC, RUN_SCRIPT_ASYNC, RUN_SCRIPT))   # region -> player-func calls
SETUP_JUMP = 0xE2          # SetupJump(x, y, z, arc) -- a climb's / a jump's arc destination
JUMP_OP = 0xDC             # Jump() -- perform the SetupJump arc (the navigable-jump signature, with SetupJump)
SET_JUMP_ANIM_OP = 0x94    # SetJumpAnimation(anim, a, b) -- the player Init's jump-clip setup
# A navigable hop is a SELF-CONTAINED arc: face -> jump-anim -> SetupJump/Jump -> land. If a
# SetupJump/Jump func ALSO does any of the following it's a scripted/cinematic sequence (a sand trap, a
# cutscene, a warp-jump), NOT player navigation -- and it references field-specific state (text, battle
# scenes, shared-script entries, destination fields) that doesn't port to a fork. Such arcs reuse
# SetupJump/Jump so they look like jumps by opcode, so scan_jumps excludes any that touch these:
NON_NAVIGABLE_OPS = frozenset((
    0x1F, 0x20, 0x95, 0x96,    # WindowSync/Async[Ex] -- a "press X!" prompt / dialogue (sand trap, cutscene)
    0x2A,                      # Battle -- a forced encounter mid-arc (sand traps spawn one)
    0x6F, 0x70,                # MoveCamera / ReleaseCamera -- a cinematic camera follow (e.g. Alexandria pan)
    0x2B, 0xB6, 0xFD,          # Field / WorldMap / PreloadField -- the "jump" warps to another field
    0x23, 0x25, 0xE8,          # Walk / InitWalk / SideWalkXZY -- a scripted walk (a hop is a JUMP, not a walk)
    0x10, 0x12, 0x14,          # RunScript / Sync / Async -- nested object scripts that won't port
    0x43, 0x44, 0x45,          # Run/Wait/StopSharedScript -- per-field concurrent helpers a fork lacks
    0xEC,                      # FadeFilter -- a screen fade (a transition, not a hop)
))
ADD_CHAR_ATTR = 0xCC       # AddCharacterAttribute(flag); flag 4 (LADDER_FLAG) = "on a ladder"
DEFINE_PC = 0x2C           # DefinePlayerCharacter -- marks the controlled player's entry
BUBBLE_OP = 0x68           # Bubble(state) -- the "!" interact prompt (ladder tread func)
RUN_SHARED_SCRIPT = 0x43   # RunSharedScript(n) -- camera/sound polish a fork doesn't have
PLAYER_UID = 250           # the controlled player's runtime UID
LADDER_FLAG = 4            # GetLadderFlag() == (attr & 4)

# the field-entrance variable token: an expression statement `set D8:02 = <i16>` right before Field.
# 05=expr, D8 02=var(class 0xD8, idx 2), 7D=push-const, <i16>, 2C=assign, 7F=end  (8 bytes).
_ENTRANCE_SET_LEN = 8


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


def _region_points(instr) -> list:
    """Unpack a ``SetRegion`` instruction's packed-32 args into (x, z) i16 points."""
    pts = []
    for i, v in enumerate(instr.args):
        if instr.arg_is_expr[i]:
            return []                       # computed polygon -- can't extract statically
        pts.append((_s16(v & 0xFFFF), _s16((v >> 16) & 0xFFFF)))
    return pts


def _zone_quad(points) -> list:
    """Normalise a region polygon to the kit's quad: drop a doubled trailing vertex, take 4 corners."""
    pts = list(points)
    if len(pts) >= 2 and pts[-1] == pts[-2]:     # the kit's own doubled last vertex (content.gateway.quad_zone);
        pts = pts[:-1]                           # stock never doubles one (0 of 2110 static SetRegions)
    return [list(p) for p in pts[:4]]


def _entrance_at(data: bytes, off: int):
    """If the instruction at ``off`` is ``set D8:02 = <i16>``, return that i16 (the arrival entrance)."""
    r = data[off:off + _ENTRANCE_SET_LEN]
    if (len(r) == _ENTRANCE_SET_LEN and r[0] == 0x05 and r[1] == 0xD8 and r[2] == 0x02
            and r[3] == 0x7D and r[6] == 0x2C and r[7] == 0x7F):
        return _s16(r[4] | (r[5] << 8))
    return None


def scan_gateways(eb_bytes) -> list:
    """Exit gateways in the script. Returns ``[{to, entrance, zone, region, face_gate, entry, off}]``, one per ``Field``.

    A gateway is an entry that holds BOTH a ``SetRegion`` (the trigger polygon) and a ``Field``
    (the destination) -- the walk-into-a-zone exit pattern. A bare ``Field`` with no region (e.g. a
    scripted cutscene warp) is intentionally skipped. The arrival entrance is the ``D8:02`` assignment
    immediately preceding the ``Field`` (default 0).

      * ``zone``      -- the kit's QUAD: the entry's first SetRegion with a doubled trailing vertex dropped, cut to
        its first 4 corners (the authoring shape every importer, the build's validation and ``region_goal`` expect).
        Its first two corners are the engine's q0 -> q1 for every stock gateway, so the facing gate reads them.
      * ``region``    -- the SAME SetRegion's raw points, ALL of them, in engine order (the engine holds up to 8,
        Quad.cs:40): what IsInQuad actually tests (content.doorface.region_contains -- for 5 to 8 points the
        ring of its ears, not the quad). Equal to ``zone`` for a stock 3- or 4-point region; longer for one of 5 to
        8 points (267 of stock's 2110 static SetRegions) and for the kit's own doubled-vertex zones. Two stock
        regions (1458 e11, 3057 e10) switch polygon by arrival entrance in tag 0; both keys hold the FIRST one, and
        their facing gate is live only on the SECOND -- its first edge is not ``zone[0] -> zone[1]``. Neither key
        applies the engine's -257 -> -157 Z rewrite in fields 1608 / 1707 (DoEventCode.cs:947): the scan does not
        know its field's id.
      * ``face_gate`` -- ``[lo, hi]`` when stock's DOOR FACING GATE guards this row's ``Field()``: the region's tag 2
        computes the exit position and lets the warp run only when he FACES it (:func:`_face_gates`;
        content.doorface.door_faced with ``window=(lo, hi)``) -- ``[48, 208]`` on every stock warp so gated. None
        when no such gate guards this warp -- including a row on the ungated branch of a region whose other
        branch is gated, a warp outside the tag 2, and the class-3 fixed-window doors, which are not modelled.
      * ``entry``     -- the region's entry index (its object slot), so rows can be matched to the script.
      * ``off``       -- where its ``Field()`` sits in the script (:func:`exits_at_start` asks whether it is reached).

    ``region``, ``face_gate``, ``entry`` and ``off`` are additive: ``zone`` is unchanged, and consumers read rows by
    key."""
    eb = EbScript.from_bytes(eb_bytes)
    out = []
    for e in eb.entries:
        if e.empty:
            continue
        zone = region = None
        fields = []                          # (target, entrance, the Field instr's offset) for each Field here
        for f in e.funcs:
            entrance = 0
            for ins in eb.instrs(f):
                if ins.op == SETREGION_OP and zone is None:
                    pts = _region_points(ins)
                    if len(pts) >= 3:
                        zone = _zone_quad(pts)
                        region = [list(p) for p in pts]
                elif ins.op == 0x05:
                    ent = _entrance_at(eb.data, ins.off)
                    if ent is not None:
                        entrance = ent
                elif ins.op == FIELD_OP:
                    tgt = ins.imm(0)
                    if tgt is not None:
                        fields.append((tgt, entrance, ins.off))
        if zone and fields:
            gates = _face_gates(eb, e)
            for tgt, entrance, off in fields:
                out.append({"to": int(tgt), "entrance": int(entrance), "zone": zone, "region": region,
                            "face_gate": gates.get(off), "entry": e.index, "off": off})
    return out


def _reached_at_start(eb, func) -> "set | None":
    """The offsets ``func`` can reach in a save where nothing has happened yet: a branch whose condition is settled
    with every Global (save) variable at 0 and the player in control goes one way, any other goes every way it can.
    None when its control flow does not decode."""
    from .eb.cfg import CfgError, FuncFlow
    from .eb.disasm import instr_expr_tokens, jump_target
    from .eb.pressclosure import USERCONTROL_SYSVAR, eval3

    def zero(o, v, _arg):
        if o == _T_SYSVAR:
            return 1 if v == USERCONTROL_SYSVAR else None
        return 0 if o >= 0xC0 and o & 3 == 0 else None               # source 0 = Global (eb.cfg.Cond)

    try:
        flow = FuncFlow.build(eb.data, func.abs_start, func.abs_end)
    except CfgError:
        return None
    seen, todo = set(), [flow.entry] if flow.blocks else []
    while todo:
        b = todo.pop()
        if b is None or b in seen:                                   # None: the jump leaves the function
            continue
        seen.add(b)
        ins, value = flow.blocks[b].instrs, None
        jump = ins[-1]
        if jump.op in (_JMP_FALSE, _JMP_TRUE) and len(ins) > 1 and ins[-2].op == SETVAR_EXPR_OP:
            value = eval3(instr_expr_tokens(eb.data, ins[-2])[0], zero)
        if value is None:
            todo += [s for s, _conds in flow.blocks[b].succs]
        else:
            todo.append(flow.block_at(jump_target(jump) if bool(value) == (jump.op == _JMP_TRUE) else jump.end))
    return {i.off for b in seen for i in flow.blocks[b].instrs}


def exits_at_start(eb_bytes, rows) -> list:
    """Which of ONE doorway's exits (its :func:`scan_gateways` rows) it can lead to in a save where nothing has
    happened yet: those whose ``Field()`` is reached then (:func:`_reached_at_start`), in a region that is armed then
    -- a door may be two regions on one spot, of which ``Main_Init`` arms one by the story (350's). One row: the door
    leads there. Several: the script also asks something a scan cannot answer (where the player stands, a variable the
    room sets). None: the door is shut at the start. Of stock's 83 doorways with several exits (the ones ``import``
    does not carry whole) 36 are settled, 4 are shut and 43 are open questions."""
    eb = EbScript.from_bytes(eb_bytes)
    cache: dict = {}

    def runs(func, off) -> bool:
        if func.abs_start not in cache:
            cache[func.abs_start] = _reached_at_start(eb, func)
        got = cache[func.abs_start]
        return got is None or off in got

    slots, armed = {g["entry"] for g in rows}, set()
    if len(slots) > 1:
        calls = [(i.imm(0), f, i.off) for e in eb.entries if not e.empty for f in e.funcs
                 for i in eb.instrs(f) if i.op == INITREGION_OP and i.imm(0) in slots]
        armed = {s for s, f, off in calls if runs(f, off)} | (slots - {s for s, _f, _off in calls})
    return [g for g in rows if (g["entry"] in armed or len(slots) == 1) and
            any(runs(f, g["off"]) for f in eb.entry(g["entry"]).funcs if f.abs_start <= g["off"] < f.abs_end)]


def scan_gateway_entries(eb_bytes) -> list:
    """Gateway region entries (a ``SetRegion`` + >=1 ``Field``), classified for faithful door carry -- the
    entry-level view that :func:`scan_gateways` flattens to one dict per ``Field``.

    Each: ``{entry_idx, zone, fields: [(to, entrance)], story_gated, entry_bytes, field_targets}``.

      * ``story_gated`` -- a conditional jump (``JMP_FALSE`` 0x02 / ``JMP_TRUE`` 0x03) tests a GLOB SAVE story
        flag (``opC4``/``opE4``) in the entry: the door's firing/destination depends on story state (~40 real
        fields, e.g. Dali Inn). The kit's declarative re-synthesis DROPS that logic (the door goes
        always-active), so such an entry is carried VERBATIM (its conditional state machine preserved; the
        GLOB conditions then read the ``[startup]``-preset story state). NOTE: it may also read MAP/transient
        vars set by the field's main logic -- a door-only carry doesn't reconstruct those (documented limit).
      * ``field_targets`` -- ``[(offset_in_entry, field_id)]`` for every ``Field()`` literal (id at instr
        offset +2), so the carry remaps destinations with a byte patch (no re-encode).
      * ``fields`` -- ``(destination, arrival_entrance)`` per ``Field()`` (the declarative view used for the
        simple, non-gated entries that keep the clean editable [[gateway]] path)."""
    eb = EbScript.from_bytes(eb_bytes)
    SETREGION, FIELD, JMP_F, JMP_T = 0x29, 0x2B, 0x02, 0x03
    out = []
    pents = None                                          # lazy: resolved once, only when a ref-bearing door needs it
    for e in eb.entries:
        if e.empty:
            continue
        zone = None
        field_ins = []                                    # (Field instr, arrival entrance)
        gated = False
        for f in e.funcs:
            entrance = 0
            ins = list(eb.instrs(f))
            for k, i in enumerate(ins):
                if i.op == SETREGION and zone is None:
                    pts = _region_points(i)
                    if len(pts) >= 3:
                        zone = _zone_quad(pts)
                elif i.op == 0x05:
                    ent = _entrance_at(eb.data, i.off)
                    if ent is not None:
                        entrance = ent
                elif i.op == FIELD and i.imm(0) is not None:
                    field_ins.append((i, entrance))
                if i.op in (JMP_F, JMP_T) and k > 0 and ins[k - 1].op == 0x05 \
                        and any(("opC4" in str(a)) or ("opE4" in str(a)) for a in ins[k - 1].args):
                    gated = True                          # a conditional jump on a GLOB save story flag
        if zone is None or not field_ins:
            continue
        base = ENTRY_TABLE_OFF + u16(eb.data, ENTRY_TABLE_OFF + e.index * ENTRY_SLOT_SIZE)   # entry start in eb.data
        ref_ops = {0x07, 0x08, 0x09, 0x10, 0x12, 0x14, 0x43}    # InitCode/Region/Object + RunScript family
        # ref CLASSIFICATION (#3, FORK_FIDELITY.md #2b): a ref-bearing gated door's carryability depends on
        # WHAT it references. "player" (RunScript on uid 250 / a PC entry index) = walk-through choreography
        # -> carriable via the player-func graft; "sibling"/"party"/"shared"/"init" = the field's own cutscene
        # logic (census: the sibling funcs hold the real Field() warps + Main_Init calls) -> verbatim-only.
        if pents is None:
            pents = resolve_player_entries(eb)            # once per field (multi-PC: ANY index aliases 250)
        kinds, pcall_tags = set(), set()
        for f in e.funcs:
            for i in eb.instrs(f):
                if i.op not in ref_ops:
                    continue
                if i.op in RUNSCRIPT_OPS:
                    uid, tag = i.imm(1), i.imm(2)
                    if uid is None or tag is None:        # an expression uid/tag -> unresolvable, force seam
                        kinds.add("sibling")
                    elif uid == UID_PLAYER or _is_player_entry(uid, pents):
                        kinds.add("player"); pcall_tags.add(int(tag))
                    elif uid in PARTY_UIDS:
                        kinds.add("party")
                    else:
                        kinds.add("sibling")
                elif i.op == 0x43:
                    kinds.add("shared")
                else:
                    kinds.add("init")
        out.append({
            "entry_idx": e.index,
            "zone": zone,
            "fields": [(int(i.imm(0)), int(ent)) for i, ent in field_ins],
            "story_gated": gated,
            # self-contained = the entry references NO other entry, so a verbatim graft needs no ref carry
            # (the door-only carry path). 17 real gated entries fail this; the player-call subset is
            # carriable via the player-func graft (extract routes it), the rest are verbatim-only seams.
            "self_contained": not kinds,
            "ref_kinds": sorted(kinds),
            "player_call_tags": sorted(pcall_tags),
            "entry_bytes": _entry_bytes(eb.data, e.index),
            "field_targets": [((i.off - base) + 2, int(i.imm(0))) for i, _ent in field_ins],
        })
    return out


def scan_region_zones(eb_bytes) -> list:
    """Every static ``SetRegion`` trigger polygon in the script (exits AND interaction/event/trap
    regions), as ``[x, z]``-corner quads. Used to keep an imported field's spawn OFF a trigger: a spawn
    inside an exit gateway instant-warps you back out the moment you arrive, and inside a tread region it
    auto-fires (e.g. a sand trap). Computed polygons (expression args) are skipped (can't place them)."""
    eb = EbScript.from_bytes(eb_bytes)
    out = []
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == SETREGION_OP:
                    pts = _region_points(ins)
                    if len(pts) >= 3:
                        out.append(_zone_quad(pts))
    return out


def _first_instr(eb, op, *, entry_index=None):
    """First instruction with opcode ``op`` (optionally restricted to one entry), or None."""
    entries = [eb.entry(entry_index)] if entry_index is not None else eb.entries
    for e in entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == op:
                    yield ins


def scan_music(eb_bytes):
    """The field BGM song id (first ``RunSoundCode(0, song)``), or None. Prefers Main_Init (entry 0)."""
    eb = EbScript.from_bytes(eb_bytes)
    for source in (0, None):                 # Main_Init first, then anywhere
        for ins in _first_instr(eb, RUN_SOUND_CODE, entry_index=source):
            if ins.imm(0) == 0 and ins.imm(1) is not None:
                return int(ins.imm(1))
    return None


def scan_encounter(eb_bytes):
    """Random-battle config, or None. ``{scenes:[s1..s4], freq, pattern}`` from the first
    ``SetRandomBattles`` + the nearest ``SetRandomBattleFrequency``."""
    eb = EbScript.from_bytes(eb_bytes)
    srb = next(_first_instr(eb, SET_RANDOM_BATTLES), None)
    if srb is None:
        return None
    if any(srb.arg_is_expr[:5]):             # computed slot/scenes -- skip
        return None
    pattern = int(srb.imm(0))
    scenes = [int(srb.imm(i)) for i in range(1, 5)]
    freq_ins = next(_first_instr(eb, SET_BATTLE_FREQ), None)
    freq = int(freq_ins.imm(0)) if (freq_ins is not None and freq_ins.imm(0) is not None) else 255
    return {"scenes": scenes, "freq": freq, "pattern": pattern}


def scan_battle_scenes(eb_bytes):
    """Sorted unique SCRIPTED battle scene ids the field's ``.eb`` enters via ``Battle`` (0x2A, btlId at
    arg 1) / ``BattleEx`` (0x8C, btlId at arg 2). The scene is ``btlId & 0x7FFF`` -- the high bit is
    Steiner's state, not the scene (``EventEngine.DoEventCode.cs:962``). Random encounters
    (``SetRandomBattles``) are NOT included (that's :func:`scan_encounter`). An expression-computed btlId
    is skipped (``imm`` returns None -- can't resolve statically). Used by ``import --verbatim`` to carry
    the donor's per-scene battle BGM (a fork's custom fldMapNo loses the engine's (field, scene) lookup)."""
    eb = EbScript.from_bytes(eb_bytes)
    out = set()
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                arg = 1 if ins.op == BATTLE_OP else 2 if ins.op == BATTLE_EX_OP else None
                if arg is None:
                    continue
                v = ins.imm(arg)
                if v is not None:
                    out.add(int(v) & BATTLE_SCENE_MASK)
    return sorted(out)


def scan_battle_numbers(eb_bytes):
    """Sorted unique battle scene ids that the field's ``.eb`` can start: the scripted ones (:func:`scan_battle_scenes`)
    and the four of EVERY ``SetRandomBattles`` (:func:`scan_encounter` reads only the first). One that the script works out
    as it runs is not in it."""
    eb, out = EbScript.from_bytes(eb_bytes), set(scan_battle_scenes(eb_bytes))
    for ins in _first_instr(eb, SET_RANDOM_BATTLES):
        out.update(int(v) for v in (ins.imm(i) for i in range(1, 5)) if v is not None)
    return sorted(out)


def scan_control_direction(eb_bytes):
    """The Main_Init ``SetControlDirection`` (TWIST) x value, or None (the WASD-vs-camera tuning)."""
    eb = EbScript.from_bytes(eb_bytes)
    ins = next(_first_instr(eb, TWIST_OP, entry_index=0), None)
    if ins is None:
        ins = next(_first_instr(eb, TWIST_OP), None)
    return None if ins is None else (None if ins.imm(0) is None else int(ins.imm(0)))


def scan_control_twist(eb_bytes):
    """BOTH operands of the Main_Init ``SetControlDirection`` (TWIST) -- ``(arg1, arg2)`` -- or ``None``.

    The engine keeps them apart (``DoEventCode.cs:1849`` -> ``FieldState.SetTwistAD``: arg1 -> ``twist.x``,
    arg2 -> ``twist.y``) and ``FieldMapActorController`` picks ONE per input device, so a caller predicting
    how a key press moves the player needs the one its device reads, not :func:`scan_control_direction`'s
    first. Stock fields do differ (354 is ``(242, 0)``, 450 ``(0, 18)``). ``None`` = no TWIST in the script
    (the engine zeroes ``twist`` on field load); an operand is ``None`` when it is computed."""
    eb = EbScript.from_bytes(eb_bytes)
    ins = next(_first_instr(eb, TWIST_OP, entry_index=0), None)
    if ins is None:
        ins = next(_first_instr(eb, TWIST_OP), None)
    if ins is None:
        return None
    a, d = ins.imm(0), ins.imm(1)
    return (None if a is None else int(a), None if d is None else int(d))


def _player_entry_index(eb):
    """Index of the controlled player's entry (the one defining the player character), or None."""
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == DEFINE_PC:
                    return e.index
    return None


def _func_ops(eb, player_index, tag):
    """The opcode set + an ``has_ladder_flag`` predicate for player function ``tag`` (or None)."""
    f = eb.entry(player_index).func_by_tag(tag)
    if f is None:
        return None, False
    ops = set()
    ladder = False
    for ins in eb.instrs(f):
        ops.add(ins.op)
        if ins.op == ADD_CHAR_ATTR and ins.imm(0) == LADDER_FLAG:
            ladder = True
    return ops, ladder


def _is_ladder_func(eb, player_index, tag) -> bool:
    """True if player function ``tag`` is a LADDER climb. The definitive signature is the ladder flag
    (``AddCharacterAttribute(4)``) -- a hold-to-climb. A SetupJump arc WITHOUT the flag is a one-shot
    navigable JUMP (see :func:`_is_jump_func`), not a ladder, so the flag is what separates them (the
    census confirms every real ladder sets it; the 10 fields that don't were jumps mis-read as ladders)."""
    ops, ladder = _func_ops(eb, player_index, tag)
    return bool(ladder)


def _is_jump_func(eb, player_index, tag) -> bool:
    """True if player function ``tag`` is a navigable JUMP arc: a ``SetupJump``+``Jump`` parabola that
    is NOT a ladder (no ladder flag) AND is SELF-CONTAINED (none of :data:`NON_NAVIGABLE_OPS`). The
    self-contained test is what separates an Ice-Cavern-style ledge HOP (face -> jump -> land) from the
    look-alikes that also use SetupJump/Jump: a Cleyra/Tree-Trunk SAND TRAP (a 'press X!' Window +
    struggle + Battle), a cinematic traversal (MoveCamera follow), a warp-jump (Field), or a scripted
    walk/nested-script sequence -- none of which are free navigation, and all of which reference
    field-specific state (text, scenes, shared-script entries, destinations) that a fork can't port."""
    ops, ladder = _func_ops(eb, player_index, tag)
    if ops is None or ladder or SETUP_JUMP not in ops or JUMP_OP not in ops:
        return False
    if ops & NON_NAVIGABLE_OPS:        # a scripted/cinematic sequence (trap, cutscene, warp), not a hop
        return False
    return True


def _is_climb_func(eb, player_index, tag) -> bool:
    """Back-compat: a climb is now strictly a flagged ladder (was: flag OR any SetupJump). Kept for any
    external caller; internal scanners use :func:`_is_ladder_func` / :func:`_is_jump_func`."""
    return _is_ladder_func(eb, player_index, tag)


def _entry_bytes(data, idx) -> bytes:
    """Raw bytes of entry ``idx`` (its type+func-table+bodies) via the entry table at ``ENTRY_TABLE_OFF``."""
    slot = ENTRY_TABLE_OFF + idx * ENTRY_SLOT_SIZE
    off, sz = u16(data, slot), u16(data, slot + 2)
    return data[ENTRY_TABLE_OFF + off:ENTRY_TABLE_OFF + off + sz]


def _climb_sequences(eb, func) -> dict:
    """The field entries a climb launches via ``STARTSEQ`` (RunSharedScript, 0x43) -- run as concurrent
    per-frame Seqs on the climber (e.g. the SetPitchAngle forward-lean: the climb ramps a pitch helper
    entry in, then out). STARTSEQ arg0 is an ENTRY index in THIS field, so a faithful fork must carry
    those entries too (not NOP the calls). Returns ``{entry_index: entry_bytes}`` (deduped)."""
    seqs = {}
    for ins in eb.instrs(func):
        if ins.op == RUN_SHARED_SCRIPT and ins.args and isinstance(ins.args[0], int):
            ei = ins.args[0]
            if 0 <= ei < eb.entry_count and ei not in seqs:
                seqs[ei] = _entry_bytes(eb.data, ei)
    return seqs


def scan_ladders(eb_bytes) -> list:
    """FF9 ladders, the truthful way: a region whose trigger ``RunScriptSync``s the player's CLIMB
    function -- where 'climb' is defined by the ladder flag / jump arcs, not just any RunScriptSync.

    Returns ``[{zone, climb_tag, trigger, bubble, climb, sequences}]``:
      * ``zone``     -- the trigger polygon (up to 4 [x, z] corners), or None if computed.
      * ``climb_tag``-- the player function tag the trigger runs (the climb).
      * ``trigger``  -- the region function tag that fires it (2 = tread/auto, 3 = action/press).
      * ``bubble``   -- whether the trigger shows the "!" interact prompt.
      * ``climb``    -- the climb function's raw bytecode, VERBATIM (STARTSEQ calls intact).
      * ``sequences``-- ``{entry_index: bytes}`` for each entry the climb launches via STARTSEQ (the
        concurrent per-frame helpers, e.g. the SetPitchAngle forward-lean); empty for simple ladders.

    The climb is verbatim because its jump coordinates are hand-tuned to the ladder's geometry +
    the fixed camera -- that perspective tuning can't be regenerated, only copied."""
    eb = EbScript.from_bytes(eb_bytes)
    pe = _player_entry_index(eb)
    if pe is None:
        return []
    out, seen = [], set()
    for e in eb.entries:
        if e.empty:
            continue
        zone = None
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == SETREGION_OP and zone is None:
                    pts = _region_points(ins)
                    if len(pts) >= 3:
                        zone = _zone_quad(pts)
        # the "!" prompt belongs to the region, not a single func -- the Bubble is usually in the tread
        # (tag 2) while the climb's RunScriptSync is in the action (tag 3); check the whole entry.
        bubble = any(ins.op == BUBBLE_OP for f in e.funcs for ins in eb.instrs(f))
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op != RUN_SCRIPT_SYNC or ins.imm(1) != PLAYER_UID:
                    continue
                tag = ins.imm(2)
                if tag is None or (e.index, tag) in seen or not _is_ladder_func(eb, pe, tag):
                    continue
                seen.add((e.index, tag))
                cf = eb.entry(pe).func_by_tag(tag)
                out.append({"zone": zone, "climb_tag": int(tag), "trigger": int(f.tag),
                            "bubble": bool(bubble), "climb": eb.data[cf.abs_start:cf.abs_end],
                            "sequences": _climb_sequences(eb, cf)})
    return out


def scan_jumps(eb_bytes) -> list:
    """FF9 navigable JUMPS -- ledge/gap hops (Ice Cavern etc.): a region whose trigger dispatches the
    player's one-shot jump-arc function (``SetupJump``+``Jump``, NOT a ladder climb). The cousin of
    :func:`scan_ladders`; the two are disjoint (ladder = has the ladder flag, jump = doesn't).

    Returns ``[{zone, trigger, bubble, jump}]``:
      * ``zone``    -- the trigger polygon (up to 4 [x, z] corners), or None if computed.
      * ``trigger`` -- "action" (press the action button in the zone, the Ice-Cavern "!"+confirm hop)
        or "tread" (auto-fires on walk-in), from whether the dispatch sits in the action (tag 3) or
        tread (tag 2) func.
      * ``bubble``  -- whether the region shows the floating "!" prompt.
      * ``jump``    -- the player's jump-arc bytecode, VERBATIM (the exact perspective-tuned world
        coords -- only copyable, like a ladder climb).

    The dispatch may be ``RunScriptSync``/``Async``/``RunScript`` and may reference the player by the
    runtime UID 250 OR by the player's entry index (Ice Cavern uses the entry index -- which is exactly
    why these jumps slipped past the uid-250-only ladder scan and were dropped on fork)."""
    eb = EbScript.from_bytes(eb_bytes)
    pe = _player_entry_index(eb)
    if pe is None:
        return []
    out, seen = [], set()
    for e in eb.entries:
        if e.empty or e.index == pe:
            continue
        zone = None
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == SETREGION_OP and zone is None:
                    pts = _region_points(ins)
                    if len(pts) >= 3:
                        zone = _zone_quad(pts)
        if zone is None:
            # The dispatching entry isn't a navigable region: either it has NO SetRegion (the jump is
            # fired from Main_Loop / a cutscene sequence -- a scripted hop, not player navigation) or its
            # SetRegion is computed (expression args -> not statically placeable). Either way it's not an
            # authorable ledge jump, so skip it. (A field can mix both: field 950 has a loop-fired hop in
            # entry 0 AND a real region jump in entry 6 -- this keeps only the latter.)
            continue
        bubble = any(ins.op == BUBBLE_OP for f in e.funcs for ins in eb.instrs(f))
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op not in DISPATCH_OPS:
                    continue
                if ins.imm(1) not in (PLAYER_UID, pe):       # not a call into the player object
                    continue
                tag = ins.imm(2)
                if tag is None or (e.index, tag) in seen or not _is_jump_func(eb, pe, tag):
                    continue
                seen.add((e.index, tag))
                jf = eb.entry(pe).func_by_tag(tag)
                trigger = "action" if int(f.tag) == 3 else "tread"
                out.append({"zone": zone, "trigger": trigger, "bubble": bool(bubble),
                            "jump": eb.data[jf.abs_start:jf.abs_end]})
    return out


# --- persistent NPCs / props (faithful fork) ---------------------------------------------
SET_MODEL_OP = 0x2F        # SetModel(model, animset)
SET_STAND_ANIM_OP = 0x33   # SetStandAnimation(pose)
MOVE_INSTANT_OP = 0xA1     # MoveInstantXZY(worldX, -worldY, worldZ) -- the object's static placement
TURN_INSTANT_OP = 0x36     # TurnInstant(dir)
SET_OBJECT_FLAGS_OP = 0x93 # SetObjectFlags(bits); bit 1 = SHOW model (off => loaded hidden, script-driven)
SHOW_MODEL_BIT = 1
INIT_OBJECT_OP = 0x09      # InitObject(slot, arg) in Main_Init -- spawns/activates object `slot`
SETVAR_EXPR_OP = 0x05      # an expression; `05 D9 idx 7D lo hi 2C 7F` = SetVar D9(idx)=const
POS_VAR_CLASS = 0xD9       # the D9 var class CreateObject/MoveInstantXZY read for x/y/z
ENTRANCE_VAR_CLASS = 0xD8  # the field-entrance var class (D8); idx 2 = the arrival entrance a warp sets
ENTRANCE_VAR_IDX = 2       # the warp sets D8:2 just before Field(); the target reads it to position the player
ASSIGN_TOK = 0x2C          # the expression assign token (`=`); its ABSENCE marks a bare var READ (a push)


def _read_object_init(eb, init_func) -> dict:
    """Decode the render-defining fields an object's Init (tag 0) sets: model/animset, pose, face, a
    literal placement (``lit``), the object's OWN local D9 consts, its SetObjectFlags, and whether it is
    the player. Shared by :func:`scan_objects` (decoded facts) and :func:`scan_objects_verbatim` (graft)."""
    model = animset = pose = face = lit = flags = None
    local: dict = {}
    player = False
    for ins in eb.instrs(init_func):
        if ins.op == DEFINE_PC:
            player = True
        elif ins.op == SETVAR_EXPR_OP:
            raw = eb.data[ins.off:ins.off + 8]
            if len(raw) >= 6 and raw[1] == POS_VAR_CLASS and raw[3] == 0x7D:
                local[raw[2]] = _s16(raw[4] | (raw[5] << 8))
        elif ins.op == SET_MODEL_OP and model is None and len(ins.args) >= 2 \
                and isinstance(ins.args[0], int):
            model, animset = int(ins.args[0]), int(ins.args[1])
        elif ins.op == SET_STAND_ANIM_OP and pose is None and ins.args and isinstance(ins.args[0], int):
            pose = int(ins.args[0])
        elif ins.op == TURN_INSTANT_OP and face is None and ins.args and isinstance(ins.args[0], int):
            face = int(ins.args[0])
        elif ins.op == MOVE_INSTANT_OP and lit is None and len(ins.args) >= 3 \
                and all(isinstance(a, int) for a in ins.args[:3]):
            lit = (_s16(int(ins.args[0])), _s16(int(ins.args[2])))      # (worldX, worldZ)
        elif ins.op == SET_OBJECT_FLAGS_OP and ins.args and isinstance(ins.args[0], int):
            flags = int(ins.args[0])                  # last wins (an object may hide then show)
    return {"model": model, "animset": animset, "pose": pose, "face": face, "lit": lit,
            "local": local, "flags": flags, "player": player}


# --- the cross-reference surface a verbatim graft must remap (docs/OBJECT_CARRY.md S3) -------------
# Every reference-bearing opcode's uid/slot operand is a 1-byte immediate (verified vs eb/_optables.py),
# so a graft remap is always a same-length in-place patch (like the ladder STARTSEQ remap). UID-space:
# 250=player, 255=self, 251-254=party, else == an entry slot. SLOT-space: Init*/STARTSEQ entry index.
# (0x44/0x45 Wait/StopSharedScript have NO operand -- they act on the current shared script -- so they
# are NOT here; same for 0x16/18/1A REPLY* which target the dynamic caller, and 0xD4/0x1D/0xA2 which act
# on self with non-uid args.)
REF_OPS = {
    0x09: {"slot": (0,), "uid": (1,)}, 0x07: {"slot": (0,), "uid": (1,)}, 0x08: {"slot": (0,), "uid": (1,)},
    0x10: {"uid": (1,)}, 0x12: {"uid": (1,)}, 0x14: {"uid": (1,)},   # RunScript[Async|Sync](level, uid, tag)
    0x24: {"uid": (0,)}, 0x39: {"uid": (0,)}, 0x3A: {"uid": (0,)},   # Walk/Show/HideObject
    0x4C: {"uid": (0, 1)},                                           # AttachObject(attached, carrying, bone)
    0x4D: {"uid": (0,)}, 0x51: {"uid": (0,)}, 0x87: {"uid": (0,)}, 0x8A: {"uid": (0,)},
    0x8F: {"uid": (0,)}, 0x95: {"uid": (0,)}, 0x96: {"uid": (0,)}, 0x97: {"uid": (0,)},
    0x9F: {"uid": (0,)}, 0xA9: {"uid": (0,)}, 0xAD: {"uid": (0,)}, 0xBB: {"uid": (0,)},
    0xBC: {"uid": (0,)}, 0xBD: {"uid": (0,)}, 0xBE: {"uid": (0,)}, 0xBF: {"uid": (0,)},
    0xB5: {"uid": (0,)}, 0xC2: {"uid": (0,)},
    0x43: {"slot": (0,)},                                            # RunSharedScript (STARTSEQ) -- entry idx
}
INIT_OPS = (0x09, 0x07, 0x08)        # the uid arg defaults to the slot when it is 0 (not an explicit ref)
RUNSCRIPT_OPS = (0x10, 0x12, 0x14)   # carry a (uid, tag) -- the tag is the player function the object calls
UID_PLAYER, UID_SELF = 250, 255
PARTY_UIDS = (251, 252, 253, 254)


def resolve_uid(uid, current_entry, player_entries=(), entry_count=0):
    """The engine's ``GetObjUID`` convention, in ONE place -- an object's uid defaults to its ENTRY INDEX,
    with reserved high ids for self / the player / party slots (engine-verified ``EventEngine.cs``: uid 0
    resolves to the object whose ``obj.uid == 0``, which defaults to entry index 0 = Main_Init). Returns
    ``(kind, targets)`` where ``targets`` is the entry index(es) a call could dispatch into (empty when it
    can't be resolved offline -- party / unknown):

      255            -> ('self',   [current_entry])
      250 or a PC    -> ('player', [player_entries...])   # 182 fields define >1 DefinePlayerCharacter
      251-254        -> ('party',  [])
      0              -> ('main',   [0])                    # Main_Init shared logic
      0 < uid < N    -> ('object', [uid])
      anything else  -> ('unknown', [])

    The single source of truth for the convention otherwise re-derived in ``forkreport._explain_call`` and
    (with a graft-specific taxonomy) ``_classify_ref`` / ``_savepoint_cluster``."""
    pents = tuple(player_entries)
    if uid == UID_SELF:
        return ("self", [current_entry])
    if uid == UID_PLAYER or uid in pents:
        return ("player", list(pents))
    if uid in PARTY_UIDS:
        return ("party", [])
    if uid == 0:
        return ("main", [0])
    if 0 <= uid < entry_count:
        return ("object", [uid])
    return ("unknown", [])


def armed_slot(ins):
    """The entry index this ONE instruction ARMS, or None -- the per-instruction semantic core of
    :func:`scan_armed_entries`, shared with the ``.ebs`` enrichment layer's own fused walk
    (``eb/ebsrc.py``) so the armed/"spawned" semantics have exactly one owner. Arms iff the op is
    one of :data:`INIT_OPS` with a LITERAL slot operand (an expression-computed slot resolves only
    at runtime -- fidelity-with-holes). ``InitObject``'s slot values 251-254 are the engine's
    PARTY-SLOT selectors (``EventEngine.DoEventCode.cs`` case NEW3: ``sid >= 251 ->
    partyUID[sid - 251]``), not entry indices -- excluded for 0x09 ONLY: the NEW/NEW2 cases
    (InitCode/InitRegion) pass the slot straight through with no party remap."""
    if ins.op not in INIT_OPS:
        return None
    slot = ins.imm(0)
    if slot is None or (ins.op == INIT_OBJECT_OP and slot in PARTY_UIDS):
        return None
    return int(slot)


def scan_armed_entries(eb) -> dict:
    """Per-entry count of the init instructions that ARM it (the :func:`armed_slot` semantics) --
    what :class:`ff9mapkit.logic_map.EntryInfo` ``spawns`` and the Workspace "not spawned" chip
    derive from; a missing key = the entry is defined but nothing in the script ever activates it.
    Takes a parsed :class:`~ff9mapkit.eb.model.EbScript`.

    The engine has THREE init ops, not one -- all of :data:`INIT_OPS` (0x07 InitCode / 0x08
    InitRegion / 0x09 InitObject) arm the entry named by their slot operand; gateway/region/helper
    entries are typically armed via 0x07/0x08 (counting only InitObject mislabeled ~77% of them
    dormant). Scanned across EVERY function of EVERY entry, not just Main_Init: a re-InitObject
    after a set_flag is a documented kit pattern, so "armed only from a talk handler" is still
    armed."""
    armed: dict = {}
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                slot = armed_slot(ins)
                if slot is not None:
                    armed[slot] = armed.get(slot, 0) + 1
    return armed


FORK_PLAYER_TAGS = frozenset((0, 1))  # a blank fork's player (Zidane) defines only Init+Loop -- a carried
#                                       object that RunScripts a player tag >= 2 dangles (softlock); that
#                                       interaction can only be lit up by a later donor-player-script graft.
RENDER_TAGS = (0, 1)                  # Init + Loop: model/pose/placement/flags/size all live here
_OBJVAR_RE = re.compile(r"op78\((\d+),")  # B_OBJSPECA expression token: op78(uid, field) -- a uid read

# --- player-function graft (docs/PLAYER_GRAFT.md): carry the donor player funcs a carried object RunScripts ---
RUN_MODEL_CODE_OP = 0x88     # RunModelCode(code, a, b, c) -> fldchar.FF9FieldCharDispatch: per-actor model settings, NOT
#   animation loads -- 0 semi-transparency blend (the PSX/Actor_Abr_<n> shader), 4 body slice (wading), 8-11 mirror,
#   16-19 footstep sounds (16 sound / 17
#   alternate-footstep sound / 18 random pitch / 19 delete). A player Init's rows are almost all footsteps.
# Every Zidane field-model FORM (GEO_MAIN_*_ZDN main/LOD F0-F5 + the ZDD disguise), so a Zidane field is not
# misread as "non-Zidane" (was {98, 93} -> the ZDD/LOD forms leaked into the non-Zidane lists, e.g. field 401
# "Zidane(ZDD)"). 93 = the blank custom-field placeholder rig (kept). A non-Zidane donor's clips won't match these.
ZIDANE_MODELS = frozenset((93, 98, 203, 432, 532, 668, 669, 670))
TEXT_OPS = frozenset((0x1F, 0x20, 0x95, 0x96))   # WindowSync/Async[Ex] -- references a .mes TXID the fork lacks
ANIM_OPS = frozenset((0x33, 0x34, 0x40, 0x94))   # Set{Stand,Walk}Animation/RunAnimation/SetJumpAnimation: MODEL-keyed clips
# --- STARTSEQ-helper closure (docs/OBJECT_CARRY.md S2 v1.5): a carried object launches a concurrent type-1
# Seq helper via STARTSEQ (0x43, an ENTRY index). The fork drops the helper -> the object refused/init_only.
# Carry the helper too (like the ladder `sequences` graft). But a bare type-1 check is WRONG: ~15 of the 164
# real helpers contain a CUTSCENE op (a MoveCamera sweep, a Battle, a Field warp, a menu) that must NOT fire in
# a static fork -- so vet the helper BODY. UNSAFE_SEQ_OPS = warp / battle / camera / menu / window / fade (the
# census found ONLY these families across all 164 helpers; reproduces the 48/32/9 flip split byte-for-byte).
UNSAFE_SEQ_OPS = frozenset((
    0x1F, 0x20, 0x21, 0x95, 0x96, 0x8E, 0xEB, 0x54, 0x53, 0xC9,   # Window* / Close*Window / Raise/WaitWindow / tile-loop
    0x2A, 0x8C, 0xD0, 0xE1, 0x1B, 0x3C, 0x4A, 0x57,               # Battle / BattleEx / BattleDialog / ...Battle...
    0x2B, 0xB6, 0xFD,                                             # Field / WorldMap / PreloadField (a warp mid-Seq)
    0x6F, 0x70,                                                   # MoveCamera / ReleaseCamera (a cutscene camera)
    0x75, 0xAA, 0xAB,                                             # Menu / Enable / DisableMenu
    0xEC,                                                         # FadeFilter
))
# the allow-list for a graft-safe player GESTURE: turn / animation / wait / head-focus / char-attr / jump-arc +
# structure (nop/jumps/return/expr/switch/wait). Anything ELSE (text, warp, camera, scripted walk, menu, sound,
# give-item, a sibling uid ref, a RunScript) disqualifies the func -> it stays refused (its object stays init_only).
SAFE_GESTURE_OPS = frozenset((
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x22,       # nop / jumps / return / expr / switch / wait
    0x36, 0x56, 0x9B, 0x51, 0x50, 0x99,                   # TurnInstant/TimedTurn/TurnToward{Position,Object}/WaitTurn/SetTurnSpeed
    #                                                        (0x51 TurnTowardObject is safe -- its object ref is vetted
    #                                                        by the carried-sibling check, like the save Moogle's 13/14/15)
    0x33, 0x34, 0x40, 0x41, 0x3F, 0x3D,                   # Set{Stand,Walk}Anim/RunAnimation/WaitAnimation/AnimFlags/AnimInOut
    0x47, 0x8B,                                           # EnableHeadFocus / SetHeadFocusMask
    0xCC, 0xCD,                                           # Add/RemoveCharacterAttribute (ladder flag etc.)
    0xE2, 0xDC, 0x9C, 0x9D, 0x94, 0xA8,                   # jump-arc: SetupJump/Jump/RunJump/RunLand/SetJumpAnim/SetPathing
))
# the extra allow-list for a DOOR-called player func (#3, FORK_FIDELITY.md #2b): a story-gated door's
# RunScript(player, T) is walk-through CHOREOGRAPHY (walk to the doorway, loop the walk anim) -- scripted-walk
# ops that rightly disqualify an NPC-TALK graft (safety "exotic") but are the whole point of a door call.
# A func within SAFE_GESTURE_OPS|DOOR_WALK_OPS that uses one of these classifies "walk": refused in the NPC
# lane (pf_ok unchanged), graftable in the DOOR lane only. Census-grounded: fields 254/1904's door funcs are
# exactly SetWalkSpeed/InitWalk/Walk/MakeAnimationLoop + turns (project-ff9-fork-fidelity-worklist #3).
DOOR_WALK_OPS = frozenset((
    0x23, 0x25, 0x26, 0x98,                               # Walk / InitWalk / SetWalkSpeed / MakeAnimationLoop
))


def _is_player_entry(val, donor_player_entry) -> bool:
    """True if ``val`` is a donor player ENTRY INDEX. ``donor_player_entry`` is an int (the primary PC) OR a
    collection of every PC entry index (182 real fields define >1 ``DefinePlayerCharacter`` -- a secondary-PC
    ref must classify as ``player``, else it leaks into ``uncarried`` and is mistaken for a closeable sibling)."""
    if donor_player_entry is None:
        return False
    if isinstance(donor_player_entry, int):
        return val == donor_player_entry
    return val in donor_player_entry


def _seq_helper_safe(eb, ei: int) -> bool:
    """Is entry ``ei`` a CLOSEABLE STARTSEQ helper (docs/OBJECT_CARRY.md S2 v1.5)? In-range + a type-1
    Seq/region entry + a BENIGN body (no :data:`UNSAFE_SEQ_OPS` cutscene op and no nested ``STARTSEQ`` --
    census: depth-1, 0 nested). A benign helper is launched as a concurrent per-frame Seq, so carrying it +
    remapping the launcher's entry-arg is the proven ladder ``sequences`` graft. An unsafe one (a MoveCamera
    sweep / a Battle / a warp) must stay refused so it can't fire in a static fork."""
    if not (0 <= ei < eb.entry_count):
        return False
    e = eb.entry(ei)
    if e.empty or _entry_bytes(eb.data, ei)[:1] != bytes([1]):   # type byte 1 = a Seq/region helper entry
        return False
    for f in e.funcs:
        for ins in eb.instrs(f):
            if ins.op == RUN_SHARED_SCRIPT or ins.op in UNSAFE_SEQ_OPS:   # nested STARTSEQ or a cutscene op
                return False
    return True


def _classify_ref(kind: str, val: int, donor_player_entry, carried_slots, self_slot: int) -> str:
    """Classify one slot/uid reference value: self | player | party | sibling | uncarried."""
    if val == self_slot:
        return "self"
    if kind == "uid":
        if val == UID_SELF:
            return "self"
        if val == UID_PLAYER or _is_player_entry(val, donor_player_entry):
            return "player"                          # 250, or the player BY ENTRY INDEX (-> 250 on graft)
        if val in PARTY_UIDS:
            return "party"
    return "sibling" if val in carried_slots else "uncarried"


def _expr_obj_uids(expr) -> list:
    """The object UIDs an expression operand reads via the ``op78(uid, field)`` token (B_OBJSPECA)."""
    return [int(m) for m in _OBJVAR_RE.findall(expr)] if isinstance(expr, str) else []


def _classify_entry_refs(eb, entry, donor_player_entry, carried_slots, self_slot):
    """Classify every outbound slot/uid reference the entry's functions make. Returns
    ``(refs, player_tags)`` -- ``refs`` is one record per reference (func_tag/op/kind/value/klass[/tag]);
    ``player_tags`` is the set of player function tags the entry RunScripts (the donor-script dependency)."""
    refs, player_tags = [], set()
    for f in entry.funcs:
        for ins in eb.instrs(f):
            spec = REF_OPS.get(ins.op)
            if spec:
                for kind in ("slot", "uid"):
                    for ai in spec.get(kind, ()):
                        if ins.arg_is_expr[ai] if ai < len(ins.arg_is_expr) else False:
                            refs.append({"func_tag": f.tag, "op": ins.op, "op_name": ins.name,
                                         "kind": kind, "arg_index": ai, "value": None, "klass": "expr"})
                            continue
                        val = ins.imm(ai)
                        if val is None:
                            continue
                        if kind == "uid" and ins.op in INIT_OPS and val == 0:
                            continue                 # uid 0 aliases the slot arg -- not an explicit ref
                        rec = {"func_tag": f.tag, "op": ins.op, "op_name": ins.name, "kind": kind,
                               "arg_index": ai, "value": int(val),
                               "klass": _classify_ref(kind, int(val), donor_player_entry, carried_slots, self_slot)}
                        if ins.op in RUNSCRIPT_OPS and ai == 1:
                            t = ins.imm(2)               # the called function tag (player OR self/sibling)
                            if t is not None:
                                rec["tag"] = int(t)
                                if rec["klass"] == "player":
                                    player_tags.add(int(t))
                        refs.append(rec)
            for ai, is_expr in enumerate(ins.arg_is_expr):
                if is_expr:
                    for uidv in _expr_obj_uids(ins.args[ai]):
                        refs.append({"func_tag": f.tag, "op": ins.op, "op_name": ins.name,
                                     "kind": "expr_objvar", "arg_index": ai, "value": uidv,
                                     "klass": _classify_ref("uid", uidv, donor_player_entry, carried_slots, self_slot)})
    return refs, player_tags


def _graft_safety(entry, refs, fork_player_tags, *, graftable_player_tags=frozenset(),
                  seq_closeable=frozenset()):
    """Per the carry policy (docs/OBJECT_CARRY.md S4): is the WHOLE entry graftable, only its
    render-defining tags (the rest reference player funcs a blank fork lacks / uncarried siblings), or
    must it be refused? Returns ``(safety, carry_tags)``. A reference is SAFE when it resolves to
    self / a carried sibling / the player at a tag the fork has / a BENIGN STARTSEQ helper the closure
    carries (``seq_closeable``); everything else (a player tag >= 2, an uncarried sibling, party, an
    expression-computed uid, an UNSAFE STARTSEQ helper) leaves its function un-graftable. A FIXPOINT then
    also drops any function that ``RunScript``s a SELF tag we are dropping (else it would dangle).
    ``seq_closeable`` defaults empty -> byte-identical to before (the v1.5 closure is opt-in)."""
    bad_tags, self_deps = set(), {}
    for r in refs:
        if r["op"] in RUNSCRIPT_OPS and r["kind"] == "uid" and r["klass"] == "self" and "tag" in r:
            self_deps.setdefault(r["func_tag"], set()).add(r["tag"])    # F depends on its own func `tag`
        if r["klass"] in ("self", "sibling"):
            ok = True
        elif r["klass"] == "player":
            # safe if the fork player has the tag (0/1) OR it WILL be grafted (the player-function graft,
            # docs/PLAYER_GRAFT.md). graftable_player_tags defaults empty -> byte-identical to before.
            ok = r.get("tag") is None or r["tag"] in fork_player_tags or r["tag"] in graftable_player_tags
        elif r["op"] == RUN_SHARED_SCRIPT and r["kind"] == "slot" and r.get("value") in seq_closeable:
            ok = True                                # an uncarried but BENIGN STARTSEQ helper -> closure carries it
        else:                                        # party / uncarried / expr / unsafe-helper -> not resolvable
            ok = False
        if not ok:
            bad_tags.add(r["func_tag"])
    changed = True
    while changed:                                   # propagate: a kept func calling a dropped func is bad
        changed = False
        for ftag, targets in self_deps.items():
            if ftag not in bad_tags and (targets & bad_tags):
                bad_tags.add(ftag)
                changed = True
    all_tags = sorted({f.tag for f in entry.funcs})
    if not bad_tags:
        return "clean", all_tags
    if any(t in bad_tags for t in RENDER_TAGS):       # can't even render faithfully -> hand back to author
        return "refuse", []
    return "init_only", [t for t in all_tags if t not in bad_tags]


def scan_objects(eb_bytes) -> list:
    """Persistent NPCs/props a real field places, for a FAITHFUL fork. Returns a list of
    ``{kind: "npc"|"prop", model, model_id, animset, pose, x, z, face, talkable, slot}``.

    FF9 spawns an object with ``InitObject(slot)`` in Main_Init (entry 0, tag 0); the object's own Init
    (tag 0) does ``SetModel`` + ``SetStandAnimation`` + a placement. We walk Main_Init in order, tracking
    the D9 position vars (``SetVar D9(0/2/4)=const``) so each ``InitObject`` records the (x,z) in force;
    then read each spawned object's Init. Placement = a LITERAL ``MoveInstantXZY(worldX,-worldY,worldZ)``
    if present, else the tracked D9 (x,z). One entry InitObject'd N times yields N instances (a row of
    boxes). SKIPPED: the player (``DefinePlayerCharacter``) and ``GEO_MAIN`` models (the party) -- and
    CUTSCENE actors fall out naturally (they have neither a literal ``MoveInstantXZY`` nor a tracked D9
    placement; they position by expression). Objects loaded HIDDEN -- ``SetObjectFlags`` without the
    show-model bit (1) -- are also skipped: those are SCRIPT-driven (a save point's moogle/book/tent, an
    event prop), shown/animated by the field script, NOT static set-dressing (carrying them places the
    machinery wrong, e.g. an always-deployed tent). A talkable object (tag 3) -> ``"npc"``; else ->
    ``"prop"``. The model + pose + placement ARE carried; dialogue TEXT is NOT (author it on the fork)."""
    from ._modeldb import MODELS                  # local: only import needs the model-name table
    eb = EbScript.from_bytes(eb_bytes)
    e0 = next((e for e in eb.entries if not e.empty and e.index == 0), None)
    f0 = e0.func_by_tag(0) if e0 else None
    if f0 is None:
        return []

    # 1) walk Main_Init: track D9(idx)=const, record each InitObject(slot) at the current (x,z)
    d9: dict = {}
    instances = []                               # (slot, x_or_None, z_or_None)
    for ins in eb.instrs(f0):
        if ins.op == SETVAR_EXPR_OP:
            raw = eb.data[ins.off:ins.off + 8]
            if len(raw) >= 6 and raw[1] == POS_VAR_CLASS and raw[3] == 0x7D:
                d9[raw[2]] = _s16(raw[4] | (raw[5] << 8))
        elif ins.op == INIT_OBJECT_OP and ins.args and isinstance(ins.args[0], int):
            instances.append((int(ins.args[0]), d9.get(0), d9.get(4)))
    slot_count: dict = {}
    for s, _x, _z in instances:
        slot_count[s] = slot_count.get(s, 0) + 1

    # 2) read each spawned object's Init
    out = []
    for slot, dx, dz in instances:
        if not 0 <= slot < eb.entry_count:
            continue
        e = eb.entry(slot)
        fi = e.func_by_tag(0) if not e.empty else None
        if fi is None:
            continue
        rd = _read_object_init(eb, fi)
        model, animset, pose, face = rd["model"], rd["animset"], rd["pose"], rd["face"]
        lit, local, flags, player = rd["lit"], rd["local"], rd["flags"], rd["player"]
        if player or model is None:
            continue
        if flags is not None and not (flags & SHOW_MODEL_BIT):
            continue                                  # loaded HIDDEN -> shown/animated by SCRIPT (a save
            #                                           point, an event prop), NOT static set-dressing
        name = MODELS.get(model)
        if name and name.startswith("GEO_MAIN"):     # the party -- not set-dressing
            continue
        if lit is not None:                          # a literal MoveInstantXZY -- the real props
            x, z = lit
        elif 0 in local and 4 in local and slot_count[slot] == 1:   # the object set its OWN single position
            x, z = local[0], local[4]                # (a kit-injected prop, or a single real D9-positioned one)
        elif dx is not None and dz is not None:      # position carried in Main_Init's D9 before InitObject
            x, z = dx, dz
        else:
            continue                                 # no STATIC placement (cutscene actor / arg-instanced) -> skip
        out.append({"kind": "npc" if e.func_by_tag(3) is not None else "prop",
                    "model": name or model, "model_id": model, "animset": animset, "pose": pose,
                    "x": int(x), "z": int(z), "face": face,
                    "talkable": e.func_by_tag(3) is not None, "slot": slot})
    return out


SAVE_MOOGLE_MODEL = 220   # GEO_NPC_F0_MOG -- the canonical save Moogle (kept: the historical name)
# Every model a real save Moogle is built on -- the seed set for the save-point cluster. CENSUS-DERIVED
# (2026-07-18): of FF9's 55 fields whose entry owns a true `Menu(4, 0)`, 41 use 220 (GEO_NPC_F0_MOG), 7 use
# 129 (GEO_NPC_F1_MOG), and 7 (Memoria / Crystal World) have NO model at all -- their save is a moogle-less
# proximity point. Seeding on 220 alone silently lost the save point on all 7 model-129 fields (Gizamaluke's
# Grotto, Mountain Path, Red Rose, S. Gate/Rest Stop, Oeilvert, Esto Gaza, Pandemonium/Maze): the cluster
# came back empty, so `extract_savepoint_director` returned None and the fork dropped the moogle with no
# warning. NOT derived by matching the GEO_NPC_F*_MOG name pattern on purpose -- the other four variants
# (196/212/198/199) exist in the game but NEVER own a save entry, and some appear as ordinary moogle NPCs in
# save fields, so a name-pattern seed would false-positive on decorative moogles. docs/SAVEPOINT.md.
SAVE_MOOGLE_MODELS = frozenset({220, 129})


def _savepoint_cluster(eb, init_slots) -> frozenset:
    """The save-Moogle CLUSTER a faithful save-point fork carries as a unit: a hidden, InitObject'd Moogle
    (model :data:`SAVE_MOOGLE_MODEL`) + the transitive closure of the hidden sibling entries it
    ``RunScript``s -- its book/feather/tent props (entries 6/7/9 in field 122). These are script-hidden
    (loaded without the show-model bit) so they're SKIPPED by default (correctly -- a hidden object is
    generally shown/animated by script and can't be statically placed); the save cluster is the recognised
    exception. The Moogle's STARTSEQ helpers are carried by the separate ``graft_seq_helpers`` closure, its
    player-pose funcs by the player graft. Returns the cluster entry indices (empty if no hidden Moogle is
    InitObject'd)."""
    def hidden_init(idx):
        if not 0 <= idx < eb.entry_count:
            return None
        e = eb.entry(idx)
        fi = e.func_by_tag(0) if not e.empty else None
        if fi is None:
            return None
        rd = _read_object_init(eb, fi)
        return rd if (rd["model"] is not None and rd["flags"] is not None
                      and not (rd["flags"] & SHOW_MODEL_BIT)) else None

    seeds = [s for s in init_slots if (hidden_init(s) or {}).get("model") in SAVE_MOOGLE_MODELS]
    cluster = set(seeds)
    frontier = list(seeds)
    while frontier:
        for f in eb.entry(frontier.pop()).funcs:
            for ins in eb.instrs(f):
                if ins.op in RUNSCRIPT_OPS and len(ins.args) >= 2 and isinstance(ins.args[1], int):
                    ref = int(ins.args[1])
                    if (0 <= ref < eb.entry_count and ref not in cluster
                            and ref not in (250, 255) and not (251 <= ref <= 254)
                            and hidden_init(ref)):              # only HIDDEN siblings (the cluster props)
                        cluster.add(ref)
                        frontier.append(ref)
    return frozenset(cluster)


def extract_savepoint_director(eb_bytes):
    """The save-sequence DIRECTOR a faithful save-Moogle carry needs: the donor field's **entry-0 tag-1**
    (the system/main entry's loop). It puppeteers the carried Moogle PURELY via shared MAP vars -- it
    ``Wait``s on a handshake var, advances the Moogle's state var through its sequence, and fires the save
    flash. Unlike the Moogle/cask it is NOT an object (never ``InitObject``'d) -- it IS the field's main-loop
    logic -- so the object carry misses it and the carried Moogle defaults to its resting pose
    (docs/SAVEPOINT.md). Returns the director's VERBATIM body bytes (to graft into the fork's empty entry-0
    tag-1), or ``None`` when the field has no save Moogle, no entry-0 tag-1, or the director makes direct
    entry references (then it isn't a clean shared-var driver -- refuse rather than dangle).

    The director drives the Moogle through shared MAP vars ONLY (zero RunScript/Init* entry refs), so it
    grafts verbatim with no remap -- the Moogle (carried) + cask (carried) + director write/read the same
    transient MAP vars, reconstituting the exact source-field state machine."""
    return savepoint_director_report(eb_bytes)[0]


def savepoint_director_report(eb_bytes):
    """:func:`extract_savepoint_director` plus the REASON it refused: ``(body_or_None, reason)``, where
    ``reason`` is ``None`` on success or a short human-readable string.

    Why this exists: the bare ``None`` was indistinguishable between "this field has no save point" and
    "this field HAS one but I won't carry its director" -- so `import --save-moogle` dropped the moogle's
    driver in silence and the fork spawned a puppet with no puppeteer. A census of the 55 save fields
    (2026-07-18) found the director is accepted on only **14** of them; the canonical Ice Cavern moogle
    (field 300) is among the 41 refused. Callers should surface ``reason`` rather than fail quietly."""
    eb = EbScript.from_bytes(eb_bytes) if isinstance(eb_bytes, (bytes, bytearray)) else eb_bytes
    e0 = eb.entry(0) if eb.entry_count > 0 else None
    f0 = e0.func_by_tag(0) if (e0 and not e0.empty) else None
    if f0 is None:
        return None, "the field has no entry-0 tag-0 (Main_Init) to read InitObject targets from"
    init_slots = [int(i.imm(0)) for i in eb.instrs(f0) if i.op == 0x09]   # InitObject targets in Main_Init
    if not _savepoint_cluster(eb, init_slots):           # no save Moogle in this field -> no director
        return None, ("no hidden save-Moogle cluster is InitObject'd from Main_Init (either the field has no "
                      "save point, or its Moogle is spawned some other way -- e.g. field 1213, whose real "
                      "model-220 Moogle is not InitObject'd from entry-0 tag-0)")
    director = e0.func_by_tag(1)
    if director is None:
        return None, "the field has a save Moogle but no entry-0 tag-1 (no main loop to carry as its director)"
    ins = list(eb.instrs(director))
    if not ins:
        return None, "the field's entry-0 tag-1 director is empty"
    # safety: a clean director references NO entries (drives the Moogle via shared vars). If it RunScripts /
    # Inits an entry, grafting it verbatim would dangle -> refuse (this field's main loop does more than drive
    # the Moogle; a future refinement would slice out just the Moogle-state portion).
    if any(i.op in (0x10, 0x12, 0x14, 0x43, 0x07, 0x08, 0x09) for i in ins):
        return None, ("this field's entry-0 tag-1 does more than drive the Moogle -- it references other "
                      "entries directly (RunScript/Init*), so grafting it verbatim would dangle. Carrying "
                      "the Moogle without it gives a puppet with no puppeteer (it will sit in its rest pose "
                      "and never run the save flourish). Pick a donor whose director is a clean shared-var "
                      "driver -- only 14 of FF9's 55 save fields qualify; field 407 (Dali/Storage Area) is "
                      "the reference one")
    body = bytearray(eb.data[ins[0].off:ins[-1].end])
    base = ins[0].off
    for i in ins:
        if i.op == 0x6B:                                 # SetBackgroundColor = the save FLASH. The donor field
            for k in range(i.off, i.end):                # restores it elsewhere (not carried), so in a fork it
                body[k - base] = 0x00                    # would persist (white pillarbox bars). NOP it in place
        # (keep the byte length so the director's relative jumps stay valid). In-game proven: the bars vanish.
    return bytes(body), None


def spawn_settle_mismatch(eb, idx):
    """The 'spawn-flash' signature of a director-driven carried object (P6.1, docs/SAVEPOINT.md): its **Init**
    raises it to one height -- a literal Y with self-relative (``op78``) X/Z -- but its **loop** settles it to
    another, via a fully-literal ``MoveInstantXZY``. A real field's entrance fade hides that one-shot
    spawn-then-move; a fork's (debug-menu warp / a custom entrance) may not, so the object visibly spawns at the wrong
    pose then snaps to rest (e.g. the save Moogle standing ON the barrel for ~100ms, then dropping IN).

    Returns ``(init_y, settle_y, init_y_offset_in_entry, size)`` when the Init Y differs from the settle Y
    (so a caller can normalise the Init Y to the settle Y -- a same-length patch in the entry's bytes), else
    ``None``. Pure detection; static, no runtime needed -- the insight the in-game capture surfaced."""
    from .eb.disasm import argsize, read_expr
    e = eb.entry(idx)
    f0 = e.func_by_tag(0) if not e.empty else None
    f1 = e.func_by_tag(1) if not e.empty else None
    if f0 is None or f1 is None:
        return None
    init_mv = next((i for i in eb.instrs(f0) if i.op == 0xA1 and len(i.arg_is_expr) >= 2
                    and i.arg_is_expr[0] and not i.arg_is_expr[1]), None)          # spawn: self X/Z, literal Y
    settle_mv = next((i for i in eb.instrs(f1) if i.op == 0xA1 and not any(i.arg_is_expr)), None)  # rest: all literal
    if init_mv is None or settle_mv is None:
        return None
    iy, sy = init_mv.imm(1), settle_mv.imm(1)
    if iy is None or sy is None or iy == sy:
        return None
    raw = eb.data[init_mv.off:init_mv.end]                                         # a1 argflags <Xexpr> Y <Zexpr>
    _, ypos = read_expr(raw, 2)                                                    # walk the self X-expr -> Y offset
    base = ENTRY_TABLE_OFF + u16(eb.data, ENTRY_TABLE_OFF + idx * ENTRY_SLOT_SIZE)   # entry start in eb.data
    return (iy, sy, (init_mv.off - base) + ypos, argsize(0xA1, 1))


def scan_objects_verbatim(eb_bytes, *, fork_player_tags=FORK_PLAYER_TAGS, graft_player_funcs=False,
                          carry_text=False, graft_seq_helpers=False, graft_savepoint=False) -> list:
    """Graft specs for a FAITHFUL fork: each persistent object's VERBATIM ``.eb`` entry plus the data
    needed to append it at a free slot, arm it, and remap its references -- the faithful counterpart of
    :func:`scan_objects` (which emits human-authored ``[[npc]]``/``[[prop]]`` stubs). Where scan_objects
    returns the DECODED facts (model/pose/pos), this carries the RAW entry bytes so the object renders
    byte-identical to the real field (no player-clone lossiness), with the cross-reference classification
    that decides the carry (docs/OBJECT_CARRY.md). The FULL entry bytes are ALWAYS carried (non-
    destructive), so a later 'graft the donor player scripts' pass can light up the deferred tags.

    Skips the same non-set-dressing objects as scan_objects (player / ``GEO_MAIN`` party / script-hidden)
    AND adds the player-entry-index guard ``scan_jumps`` uses. One dict per carried object (grouped by
    donor slot):
      ``donor_idx, entry_bytes, kind, model, model_id, animset, pose, face, instances[{arg,x,z}],
      self_positions, needs_d9{idx:val}, donor_player_entry, donor_player_entries, refs[...],
      player_tags_needed[...], graft_safety("clean"|"init_only"|"refuse"), carry_tags[...], seqs[...]``.

    ``graft_seq_helpers`` (docs/OBJECT_CARRY.md S2 v1.5): when on, an object whose only blocker is an
    uncarried but BENIGN ``STARTSEQ`` (RunSharedScript) helper entry is un-refused -- the closure carries the
    helper too (``seqs``: one ``{entry, bytes}`` per distinct closeable helper the object launches from a kept
    tag) and ``build`` appends + remaps it like the ladder ``sequences`` graft. OFF by default -> byte-identical.
    """
    from ._modeldb import MODELS
    eb = EbScript.from_bytes(eb_bytes)
    pents = resolve_player_entries(eb)           # ALL DefinePlayerCharacter entries (182 fields define >1)
    dpe = pents[0] if pents else None            # the primary, kept for the sidecar/grafter back-compat
    e0 = next((e for e in eb.entries if not e.empty and e.index == 0), None)
    f0 = e0.func_by_tag(0) if e0 else None
    if f0 is None:
        return []

    # 1) walk Main_Init: each InitObject records the D9 position snapshot in force + its instancing arg
    d9: dict = {}
    grouped: dict = {}
    order = []
    for ins in eb.instrs(f0):
        if ins.op == SETVAR_EXPR_OP:
            raw = eb.data[ins.off:ins.off + 8]
            if len(raw) >= 6 and raw[1] == POS_VAR_CLASS and raw[3] == 0x7D:
                d9[raw[2]] = _s16(raw[4] | (raw[5] << 8))
        elif ins.op == INIT_OBJECT_OP and ins.args and isinstance(ins.args[0], int):
            slot = int(ins.args[0])
            arg = int(ins.args[1]) if len(ins.args) >= 2 and isinstance(ins.args[1], int) else 0
            if slot not in grouped:
                grouped[slot] = []
                order.append(slot)
            grouped[slot].append((arg, dict(d9)))

    # the recognised save-Moogle cluster (hidden Moogle + its hidden book/feather/tent props): carried as a
    # UNIT despite being script-hidden, so a forked field's save point comes along verbatim (docs/SAVEPOINT.md).
    savepoint_cluster = _savepoint_cluster(eb, order) if graft_savepoint else frozenset()

    # 2) which slots are actually carried (apply the skip rules first, so sibling refs classify right)
    info: dict = {}
    for slot in order:
        if not 0 <= slot < eb.entry_count or slot in pents:      # player-entry guard (every PC, as scan_jumps does)
            continue
        e = eb.entry(slot)
        fi = e.func_by_tag(0) if not e.empty else None
        if fi is None:
            continue
        rd = _read_object_init(eb, fi)
        if rd["player"] or rd["model"] is None:
            continue
        if rd["flags"] is not None and not (rd["flags"] & SHOW_MODEL_BIT) and slot not in savepoint_cluster:
            continue                                             # script-hidden (save machinery / event)
        name = MODELS.get(rd["model"])
        if name and name.startswith("GEO_MAIN"):                 # the party -- not set-dressing
            continue
        info[slot] = rd
    carried = set(info)

    # the player funcs the player-function graft WILL carry (docs/PLAYER_GRAFT.md): those tags become SAFE,
    # flipping an object from init_only to whole-entry. OFF by default (byte-identical). scan_player_funcs
    # calls scan_objects_verbatim with graft_player_funcs OFF (its default), so there is no recursion --
    # ``graft_savepoint`` is threaded so it sees the save cluster's player tags (13/14/15). ``carry_text``
    # ALSO admits a "text" player func (its window TXID is carried + remapped by content.textcarry, so its
    # bytes are graft-safe once the text ships) -- so the seeding object carries its interactive tag whole.
    graftable_player = frozenset()
    if graft_player_funcs:
        ok = {"clean", "text"} if carry_text else {"clean"}
        graftable_player = frozenset(p["donor_tag"] for p in scan_player_funcs(eb_bytes, graft_savepoint=graft_savepoint)
                                     if p["safety"] in ok)

    # the BENIGN STARTSEQ helpers the closure carries (docs/OBJECT_CARRY.md S2 v1.5): every uncarried entry a
    # carried object launches via STARTSEQ that passes the body vet. OFF by default (byte-identical). These make
    # a STARTSEQ ref SAFE in _graft_safety, flipping an object refuse->graftable / init_only->whole-entry.
    seq_closeable = frozenset()
    if graft_seq_helpers:
        cand = set()
        for slot in carried:
            for f in eb.entry(slot).funcs:
                for ins in eb.instrs(f):
                    if ins.op == RUN_SHARED_SCRIPT and ins.args and isinstance(ins.args[0], int):
                        ei = int(ins.args[0])
                        if ei not in carried:                # a carried sibling already resolves; vet the rest
                            cand.add(ei)
        seq_closeable = frozenset(ei for ei in cand if _seq_helper_safe(eb, ei))

    # 3) build a graft spec per carried object
    out = []
    for slot in order:
        if slot not in info:
            continue
        rd = info[slot]
        e = eb.entry(slot)
        insts = grouped[slot]
        # An object SELF-POSITIONS when its own Init pins its placement -- a literal MoveInstantXZY, or
        # local D9(0)/D9(4) sets (a fixed spot, OR a per-arg row's base that it offsets by the arg).
        # Otherwise it inherits the D9 snapshot in force at its InitObject (carried as needs_d9).
        self_positions = rd["lit"] is not None or (0 in rd["local"] and 4 in rd["local"])
        # #13(a): collapse DUPLICATE-arg InitObjects. InitObject(slot, arg) addresses INSTANCE `arg`, so
        # the same (slot, arg) emitted twice is one instance re-init'd -- the donor's beat director runs
        # just one site per beat, but a synth fork (no director) would emit both and STACK identical
        # copies (forking the Dali shop, DAF is InitObject'd twice at arg 0 -> a stacked pair). DISTINCT
        # args are a genuine row (field-122 BBX: args 128/129/130, one entry offset per arg) and are kept.
        instances, seen_args = [], set()
        for arg, snap in insts:
            if arg in seen_args:
                continue
            seen_args.add(arg)
            if rd["lit"] is not None:
                x, z = rd["lit"]
            elif self_positions:
                x, z = rd["local"][0], rd["local"][4]
            elif 0 in snap and 4 in snap:
                x, z = snap[0], snap[4]
            else:
                x, z = None, None
            instances.append({"arg": arg, "x": x, "z": z})
        needs_d9: dict = {}
        if not self_positions:                                   # Main_Init-D9-positioned (the moogle class)
            snap0 = insts[0][1]
            needs_d9 = {i: snap0[i] for i in (0, 2, 4) if i in snap0}
        refs, player_tags = _classify_entry_refs(eb, e, pents, carried, slot)
        safety, carry_tags = _graft_safety(e, refs, fork_player_tags, graftable_player_tags=graftable_player,
                                           seq_closeable=seq_closeable)
        spec = {
            "donor_idx": slot,
            "entry_bytes": _entry_bytes(eb.data, slot),          # VERBATIM (full entry, all tags)
            "kind": "npc" if e.func_by_tag(3) is not None else "prop",
            "model": MODELS.get(rd["model"], rd["model"]), "model_id": rd["model"],
            "animset": rd["animset"], "pose": rd["pose"], "face": rd["face"],
            "instances": instances, "self_positions": self_positions, "needs_d9": needs_d9,
            "donor_player_entry": dpe, "donor_player_entries": pents,
            "refs": refs, "player_tags_needed": sorted(player_tags),
            "graft_safety": safety, "carry_tags": carry_tags,
        }
        # P6.1 spawn-flash (docs/SAVEPOINT.md): an object whose Init height != its settled height shows a
        # one-shot spawn-then-move on a fork (the source field's entrance fade hides it; a fork's may not).
        mism = spawn_settle_mismatch(eb, slot)
        if mism:
            iy, sy, pos, sz = mism
            if graft_savepoint and slot in savepoint_cluster and rd["model"] in SAVE_MOOGLE_MODELS:
                b = bytearray(spec["entry_bytes"])              # AUTO-FIX the save Moogle: spawn at the in-barrel Y
                b[pos:pos + sz] = (int(sy) & ((1 << (8 * sz)) - 1)).to_bytes(sz, "little")
                spec["entry_bytes"] = bytes(b)
            else:
                spec["spawn_flash"] = {"init_y": iy, "settle_y": sy}   # LINT signal for any other such object
        if seq_closeable:                                        # the closeable helpers this object launches
            keep = set(carry_tags)                               # from a KEPT tag (a dropped tag's Seq never runs)
            seqs, seen = [], set()
            for f in e.funcs:
                if f.tag not in keep:
                    continue
                for ins in eb.instrs(f):
                    if ins.op == RUN_SHARED_SCRIPT and ins.args and isinstance(ins.args[0], int):
                        ei = int(ins.args[0])
                        if ei in seq_closeable and ei not in seen:
                            seen.add(ei)
                            seqs.append({"entry": ei, "bytes": _entry_bytes(eb.data, ei)})
            if seqs:
                spec["seqs"] = seqs
        out.append(spec)
    return out


def resolve_player_entries(eb) -> list:
    """Every entry index that defines a player character (``DefinePlayerCharacter`` 0x2C). A field can have
    MORE THAN ONE (fields 820/108/316-319/332/...); :func:`_player_entry_index` returns only the FIRST, which
    misses a referenced func defined on a later player entry."""
    return [e.index for e in eb.entries if not e.empty
            and any(ins.op == DEFINE_PC for f in e.funcs for ins in eb.instrs(f))]


TEMPLATE_FOOTSTEPS = (912, 912)    # the blank template player's (code 16, code 17) sounds -- content.npc.player_footsteps


def scan_player_footsteps(eb_bytes) -> dict | None:
    """The donor's own ZIDANE footstep sounds: the most common literal ``RunModelCode`` 16 (normal) and 17 (the
    alternate-footstep floor) sound across EVERY function of the donor's first Zidane-form player entry. The fork
    player is the template Zidane, so his are the footsteps to carry: a field with several player entries (350:
    Zidane, Vivi, Garnet -- scenario-gated) has a pair per character, and another character's on him would be wrong.
    Stock registers them in the Init or in a footstep function its Main_Init and Main_Reinit both call (field 50's
    Zidane_11). Returns ``{"footstep", "footstep_alt", "rows", "model"}``, or None when no Zidane entry registers
    both kinds."""
    from collections import Counter
    eb = EbScript.from_bytes(bytes(eb_bytes))
    pe = next((e for e in resolve_player_entries(eb) if _player_model(eb, e) in ZIDANE_MODELS), None)
    if pe is None:
        return None
    model = _player_model(eb, pe)
    by = {16: Counter(), 17: Counter()}
    for f in eb.entry(pe).funcs:
        for ins in eb.instrs(f):
            if ins.op == RUN_MODEL_CODE_OP and len(ins.args) == 4 and not any(ins.arg_is_expr) \
                    and int(ins.args[0]) in by:
                by[int(ins.args[0])][int(ins.args[3])] += 1
    if not by[16] or not by[17]:
        return None
    return {"footstep": by[16].most_common(1)[0][0], "footstep_alt": by[17].most_common(1)[0][0],
            "rows": sum(by[16].values()) + sum(by[17].values()), "model": model}


def _player_model(eb, player_entry_index):
    """The model id the player entry's Init ``SetModel``s (the donor player rig), or None."""
    fi = eb.entry(player_entry_index).func_by_tag(0) if 0 <= player_entry_index < eb.entry_count else None
    return _read_object_init(eb, fi)["model"] if fi is not None else None


def scan_player_arrivals(eb_bytes) -> dict:
    """The player's per-ENTRANCE arrival table -- how a real field positions the player based on which door
    they walked in through (#9). A warp sets the entrance var ``D8:2`` then ``Field()``; the target field's
    player Init READS ``D8:2`` (a bare ``05 D8 02 7F`` push feeding a ``0x06`` switch) and branches to one
    ``D9(0)/D9(4)/D9(6)`` (x/z/face) placement block per entrance.

    Returns ``{reads_entrance, arrivals, distinct}``: ``arrivals`` = the ``(x, z, face)`` blocks in bytecode
    order (``face`` may be None); ``distinct`` = the count of UNIQUE ``(x, z)`` spots. A ``--verbatim`` fork
    ships this whole Init verbatim, so per-door arrival is FAITHFUL; a SYNTHESIZED fork re-authors the player
    with a single ``[player] spawn``, collapsing the table -- so ``reads_entrance and distinct > 1`` is the #9
    signal that a synth fork loses per-door spawn (``fork-report`` surfaces it; ``--verbatim`` preserves it).
    Read-only; never raises on an odd field (returns the empty table)."""
    try:
        eb = eb_bytes if isinstance(eb_bytes, EbScript) else EbScript.from_bytes(eb_bytes)
        pents = resolve_player_entries(eb)
        init = eb.entry(pents[0]).func_by_tag(0) if pents else None
        if init is None:
            return {"reads_entrance": False, "arrivals": [], "distinct": 0}
        reads_entrance = False
        blocks, cur = [], {}
        for ins in eb.instrs(init):
            if ins.op != SETVAR_EXPR_OP:
                continue
            raw = eb.data[ins.off:ins.end]
            # entrance READ: an expr mentioning D8:2 with NO assign token -- the bare push feeding the arrival
            # switch. (The entrance WRITE `... D8 02 7D <i16> 2C 7F` is a gateway exit, not the player Init.)
            if (len(raw) >= 4 and raw[1] == ENTRANCE_VAR_CLASS and raw[2] == ENTRANCE_VAR_IDX
                    and ASSIGN_TOK not in raw):
                reads_entrance = True
            # an arrival block: `05 D9 idx 7D lo hi 2C 7F` const-sets; a new D9(0) opens the next block.
            if len(raw) >= 8 and raw[1] == POS_VAR_CLASS and raw[3] == 0x7D and raw[6] == ASSIGN_TOK:
                idx, val = raw[2], _s16(raw[4] | (raw[5] << 8))
                if idx == 0 and cur:
                    blocks.append(cur)
                    cur = {}
                cur[idx] = val
        if cur:
            blocks.append(cur)
        arrivals = [(b[0], b[4], b.get(6)) for b in blocks if 0 in b and 4 in b]
        distinct = len({(x, z) for x, z, _f in arrivals})
        return {"reads_entrance": reads_entrance, "arrivals": arrivals, "distinct": distinct}
    except (ValueError, IndexError, KeyError):
        return {"reads_entrance": False, "arrivals": [], "distinct": 0}


def scan_arrival_table(eb_bytes) -> dict:
    """The ATTRIBUTED per-entrance arrival table -- :func:`scan_player_arrivals` recovers the placement
    blocks in bytecode order; this recovers WHICH entrance each serves, so an importer can re-author the
    donor's table as ``[[player.arrival]]`` rows (the field-entry arc, rung 5). Handles both real forms:

    * the SWITCH form (Alexandria 100): a bare ``D8:2`` read feeding a ``0x06/0x0B`` switch --
      ``eb.disasm.decode_switch`` yields (entrance value -> case target); the ``D9(0)/D9(4)/D9(6)/D9(2)``
      const run at each target is that entrance's placement, the default edge's run is the DEFAULT.
    * the IF-CHAIN form (field 706 / every kit-compiled ``[[player.arrival]]``): ``if (D8:2 == N)`` +
      JMP_FALSE + the const run -- so an authored table round-trips through this same decoder.

    With no switch, the leading const run right after the bare read is the default (the blank-template
    shape). Returns ``{reads_entrance, table: [{entrance, pos, face, y}], default: {pos, face, y}|None,
    unattributed: <case targets with no parseable run>}``; ``face``/``y`` are None when the block doesn't
    set them. Read-only; never raises on an odd field (returns the empty table)."""
    from .eb.disasm import decode_switch
    empty = {"reads_entrance": False, "table": [], "default": None, "unattributed": 0}
    try:
        eb = eb_bytes if isinstance(eb_bytes, EbScript) else EbScript.from_bytes(eb_bytes)
        pents = resolve_player_entries(eb)
        init = eb.entry(pents[0]).func_by_tag(0) if pents else None
        if init is None:
            return empty
        instrs = list(eb.instrs(init))
        by_off = {i.off: i for i in instrs}

        def _d9_run(off):
            """{idx: val} of the consecutive SetVar D9(idx)=const instrs starting at *off* (None if none)."""
            blk = {}
            while off in by_off:
                i = by_off[off]
                raw = eb.data[i.off:i.end]
                if not (i.op == SETVAR_EXPR_OP and len(raw) == 8 and raw[1] == POS_VAR_CLASS
                        and raw[3] == 0x7D and raw[6] == ASSIGN_TOK):
                    break
                blk[raw[2]] = _s16(raw[4] | (raw[5] << 8))
                off = i.end
            return blk if 0 in blk and 4 in blk else None

        def _placed(blk):
            return {"pos": [blk[0], blk[4]], "face": blk.get(6), "y": blk.get(2)}

        reads, table, default, unattributed = False, [], None, 0
        prev_bare_read = False
        for k, ins in enumerate(instrs):
            raw = eb.data[ins.off:ins.end]
            bare_read = (ins.op == SETVAR_EXPR_OP and len(raw) == 4
                         and raw[1] == ENTRANCE_VAR_CLASS and raw[2] == ENTRANCE_VAR_IDX)
            if bare_read:
                reads = True
            # SWITCH form: the read immediately feeds the dispatch
            if prev_bare_read and ins.op in (0x06, 0x0B, 0x0D):
                sw = decode_switch(ins)
                for edge in (sw.edges if sw else []):
                    blk = _d9_run(edge.target)
                    if edge.is_default:
                        default = default or (_placed(blk) if blk else None)
                    elif blk:
                        table.append({"entrance": int(edge.value), **_placed(blk)})
                    else:
                        unattributed += 1
            # blank-template / kit shape: the read then straight into the default const run
            elif prev_bare_read and default is None:
                blk = _d9_run(ins.off)
                if blk:
                    default = _placed(blk)
            # IF-CHAIN form: `if (D8:2 == N)` cond + JMP_FALSE + the const run
            if (ins.op == SETVAR_EXPR_OP and len(raw) == 8 and raw[1] == ENTRANCE_VAR_CLASS
                    and raw[2] == ENTRANCE_VAR_IDX and raw[3] == 0x7D and raw[6] == 0x20
                    and k + 1 < len(instrs) and instrs[k + 1].op == 0x02):
                reads = True
                blk = _d9_run(instrs[k + 1].end)
                if blk:
                    table.append({"entrance": _s16(raw[4] | (raw[5] << 8)), **_placed(blk)})
            prev_bare_read = bare_read
        return {"reads_entrance": reads, "table": table, "default": default, "unattributed": unattributed}
    except (ValueError, IndexError, KeyError):
        return empty


def _player_init_packs(eb, player_entries) -> list:
    """The literal ``RunModelCode`` rows in the player Init(s) -- historically called "animation-pack loads", but the
    engine's dispatch (fldchar.cs) has no load among its codes: they are per-actor model settings, in a player Init
    almost always the FOOTSTEP registrations (16/17/18, see RUN_MODEL_CODE_OP). Splicing them into the fork player
    Init (docs/PLAYER_GRAFT.md S4) is what gives a fork its donor's own footstep sounds."""
    packs = []
    for pe in player_entries:
        fi = eb.entry(pe).func_by_tag(0)
        if fi is None:
            continue
        for ins in eb.instrs(fi):
            if ins.op == RUN_MODEL_CODE_OP and ins.args and not any(ins.arg_is_expr):
                t = tuple(int(a) for a in ins.args)
                if t not in packs:
                    packs.append(t)
    return packs


def _player_func_safety(eb, func, donor_model, donor_player_entry, carried_siblings=frozenset()):
    """Classify a referenced player function for graftability (docs/PLAYER_GRAFT.md S2). Returns
    ``(safety, runscript_tags, sibling_refs)`` -- safety in clean | walk | text | sibling | transitive |
    model | exotic | missing. Only ``clean`` is v1-graftable in the NPC lane; ``walk`` (a gesture func that
    also uses :data:`DOOR_WALK_OPS` scripted-walk ops -- a split OF the old "exotic", so the NPC lane is
    unchanged) is graftable only from the DOOR-carry lane (#3). The rest keep the seeding object ``init_only``
    (lint-warned). A uid ref to a CARRIED sibling (in ``carried_siblings``) does NOT refuse -- it is recorded
    in ``sibling_refs`` to be remapped to the sibling's fork slot at graft (the save Moogle's player funcs
    13/14/15 ``TurnTowardObject`` the carried Moogle); only an UNCARRIED sibling refuses."""
    if func is None:
        return "missing", [], []
    ops, rs_tags, sibling_refs, uncarried = set(), [], [], False
    for ins in eb.instrs(func):
        ops.add(ins.op)
        spec = REF_OPS.get(ins.op)
        if spec:
            for ai in spec.get("uid", ()):
                if ai >= len(ins.arg_is_expr) or ins.arg_is_expr[ai]:
                    continue
                v = ins.imm(ai)
                if v is None or (ins.op in INIT_OPS and v == 0):
                    continue
                if v in (UID_PLAYER, UID_SELF) or (donor_player_entry is not None and v == donor_player_entry):
                    if ins.op in RUNSCRIPT_OPS and ai == 1:
                        t = ins.imm(2)
                        if t is not None:
                            rs_tags.append(int(t))        # a player->player call (transitive; depth-0 in practice)
                elif int(v) in carried_siblings:
                    sibling_refs.append(int(v))           # a CARRIED sibling -> graftable (remap the uid at graft)
                else:
                    uncarried = True                      # a party / uncarried-sibling uid ref -> can't resolve
    if ops & TEXT_OPS:
        return "text", rs_tags, sibling_refs              # needs a .mes the fork doesn't carry -> v1.5
    if uncarried:
        return "sibling", rs_tags, sibling_refs           # references an uncarried object -> can't resolve on a fork
    if rs_tags:
        return "transitive", rs_tags, sibling_refs        # depth-0 census -> v1 refuses (no closure walker)
    if (ops & ANIM_OPS) and donor_model not in ZIDANE_MODELS:
        return "model", rs_tags, sibling_refs             # clip ids are another character's -> wrong on Zidane
    if ops - SAFE_GESTURE_OPS:
        if not (ops - SAFE_GESTURE_OPS - DOOR_WALK_OPS):
            return "walk", rs_tags, sibling_refs          # gesture + scripted-walk ONLY -> door-lane graftable (#3)
        return "exotic", rs_tags, sibling_refs            # warp / camera / menu / sound / give
    return "clean", rs_tags, sibling_refs


def scan_player_funcs(eb_bytes, *, graft_savepoint=False, extra_tags=()) -> list:
    """The donor PLAYER functions a fork must graft so its carried objects' INTERACTIONS fire -- the tags an
    object's interactive func ``RunScript``s (the object scanner's ``player_tags_needed``). One spec per needed
    tag: ``{donor_tag, safety, body (verbatim), runscript_tags, donor_player_entry, donor_player_model,
    donor_init_packs}``. ``safety == "clean"`` is v1-graftable (grafted onto the fork player via
    ``edit.add_function`` at a fresh tag); the rest keep the seeding object ``init_only``. The donor tag is
    later remapped to a fresh fork-player tag (docs/PLAYER_GRAFT.md). ``extra_tags`` adds tags needed by a
    NON-object caller (a story-gated door's walk-through RunScript, #3) to the census -- same specs, same
    safety classification; the DOOR lane then accepts "walk" where the NPC lane doesn't."""
    eb = EbScript.from_bytes(eb_bytes)
    specs = scan_objects_verbatim(eb_bytes, graft_savepoint=graft_savepoint)
    needed = sorted({t for s in specs for t in s["player_tags_needed"]} | set(extra_tags))
    if not needed:
        return []
    carried = frozenset(s["donor_idx"] for s in specs)       # a player func may TurnTowardObject a carried sibling
    pents = resolve_player_entries(eb)
    if not pents:
        return []
    model = _player_model(eb, pents[0])
    packs = _player_init_packs(eb, pents)
    out = []
    for tag in needed:
        func = pe = None
        for p in pents:
            func = eb.entry(p).func_by_tag(tag)
            if func is not None:
                pe = p
                break
        safety, rs_tags, sibling_refs = _player_func_safety(eb, func, model, pe, carried_siblings=carried)
        out.append({"donor_tag": tag, "safety": safety,
                    "body": eb.data[func.abs_start:func.abs_end] if func is not None else b"",
                    "runscript_tags": rs_tags, "sibling_refs": sibling_refs, "donor_player_entry": pe,
                    "donor_player_model": model, "donor_init_packs": packs})
    return out


def scan_content(eb_bytes) -> dict:
    """All importable content from a field's ``.eb`` in one pass: ``{gateways, music, encounter,
    control_direction, ladders, jumps, objects, objects_verbatim}`` (inverse of the injectors)."""
    return {
        "gateways": scan_gateways(eb_bytes),
        "music": scan_music(eb_bytes),
        "encounter": scan_encounter(eb_bytes),
        "control_direction": scan_control_direction(eb_bytes),
        "ladders": scan_ladders(eb_bytes),
        "jumps": scan_jumps(eb_bytes),
        "objects": scan_objects(eb_bytes),
        # the STARTSEQ-helper closure (docs/OBJECT_CARRY.md S2 v1.5) is a pure fidelity win for the import
        # carry, so the import-content aggregator scans WITH it (the default `import` path reads this).
        "objects_verbatim": scan_objects_verbatim(eb_bytes, graft_seq_helpers=True),
    }


def _entry_has_region(eb, entry) -> bool:
    """True if any function in ``entry`` contains a ``SetRegion`` (so its ``Field`` ops are walk-in)."""
    for f in entry.funcs:
        for ins in eb.instrs(f):
            if ins.op == SETREGION_OP:
                return True
    return False


def _classify_trigger(entry_index: int, tag: int) -> str:
    """Cheap classification of a scripted warp from its host entry/tag (grounded in the real-bytes
    survey): Main_Init -> auto-on-entry; tag 10 -> after-battle reinit; tag 1 -> cutscene/sequence loop."""
    if entry_index == 0 and tag == 0:
        return "auto-on-entry"
    if tag == 10:
        return "after-battle"
    if tag == 1:
        return "cutscene-loop"
    return "scripted"


def scan_all_warps(eb_bytes) -> dict:
    """Every field-to-field connection in the script, classified by KIND -- the import-chain taxonomy.
    Returns ``{walk_in, scripted, overworld_exits}``:

      * ``walk_in``         -- a ``SetRegion``+``Field`` region exit (from :func:`scan_gateways`); the
        player walks into a zone. Each carries the extra ``story_conditional`` flag: True when >=2
        edges share a BYTE-IDENTICAL zone polygon but reach DIFFERENT destinations -- FF9's stacked /
        ``if(flag){A}else{B}`` story-conditional door (only one taken per story state; re-author it as ONE
        ``[[gateway]]`` with ``later``). ~2.9% of real region exits; the rest are plain unconditional doors.
      * ``scripted``        -- ``[{to, entrance, host_entry, host_tag, trigger}]`` for a bare ``Field()``
        whose entry has NO region (cutscene / teleport / post-battle warp), and for every ``ChangeDisc``
        (its 14-bit field; those rows add ``via = "ChangeDisc"``). Target + entrance are
        literals (FF9 never computes a warp id). ~41% of real connectivity is scripted, so the strict
        walk-in scan alone misses a lot -- but these are predominantly one-way story transitions, so a
        walk should treat them as seams by default, not auto-followed.
      * ``overworld_exits`` -- sorted ``WorldMap`` (0xB6) operands: WORLD-MAP LOCATION ids (e.g.
        9000-9012), NOT field ids. A 'this screen leaves to the overworld' marker, never a graph edge.

    Shared chocobo/mognet menu warps (2950-2955) are filtered out (they appear in nearly every field).
    Field ops in a region-bearing entry are attributed to ``walk_in`` (matching :func:`scan_gateways`)."""
    eb = EbScript.from_bytes(eb_bytes)

    walk_in = scan_gateways(eb_bytes)
    by_zone: dict = {}
    for g in walk_in:
        by_zone.setdefault(tuple(map(tuple, g["zone"])), set()).add(g["to"])
    for g in walk_in:
        g["story_conditional"] = len(by_zone[tuple(map(tuple, g["zone"]))]) > 1

    from .content.verbatim import CHANGE_DISC_OP, warp_dest     # local: content.object imports this module
    scripted, overworld = [], []
    for e in eb.entries:
        if e.empty:
            continue
        region_entry = _entry_has_region(eb, e)
        for f in e.funcs:
            entrance = 0
            for ins in eb.instrs(f):
                if ins.op == 0x05:
                    ent = _entrance_at(eb.data, ins.off)
                    if ent is not None:
                        entrance = ent
                elif ins.op == WORLDMAP_OP:
                    loc = ins.imm(0)
                    if loc is not None:
                        overworld.append(int(loc))
                elif ins.op == FIELD_OP and not region_entry:
                    tgt = ins.imm(0)
                    if tgt is None or int(tgt) in SHARED_MENU_WARPS:
                        continue
                    scripted.append({"to": int(tgt), "entrance": int(entrance),
                                     "host_entry": e.index, "host_tag": int(f.tag),
                                     "trigger": _classify_trigger(e.index, f.tag)})
                elif ins.op == CHANGE_DISC_OP:
                    # a disc change is a scripted warp too (stock 70 -> 800, 1800 -> 1812, 2750 -> 3052) --
                    # in ANY entry: scan_gateways only claims Field(), so a region entry's would vanish
                    tgt = warp_dest(ins)
                    if tgt is None or tgt in SHARED_MENU_WARPS:
                        continue
                    scripted.append({"to": tgt, "entrance": int(entrance),
                                     "host_entry": e.index, "host_tag": int(f.tag),
                                     "trigger": _classify_trigger(e.index, f.tag), "via": "ChangeDisc"})
    return {"walk_in": walk_in, "scripted": scripted, "overworld_exits": sorted(set(overworld))}


# --- GLOB story-flag scanners (cross-field flag dependencies; raw-byte, like _entrance_at) ---
# Filters to GLOBAL bools (save-persistent gEventGlobal). MAP bools (0xC5/0xE5) are per-field TRANSIENT
# -> never a cross-field dependency, so _glob_var_token returns None for them.
GLOB_BOOL_SHORT = 0xC4    # Global+Bit, idx <= 0xFF (1-byte index)
GLOB_BOOL_LONG = 0xE4     # Global+Bit, long-index form (class | 0x20) for idx > 0xFF (2-byte LE)
_PUSH_CONST16 = 0x7D
_T_ASSIGN = 0x2C
_T_OR_ASSIGN = 0x3F
_T_NOT = 0x0E
_T_END = 0x7F
_JMP_FALSE = 0x02
_JMP_TRUE = 0x03
_RETURN = 0x04            # eb/opcodes.RETURN == bytes([0x04])
_T_MINUS = 0x15           # B_MINUS
_T_LT = 0x18              # B_LT
_T_GT = 0x19              # B_GT
_T_AND = 0x24             # B_AND
_T_OROR = 0x28            # B_OROR
_T_ANGLE2 = 0x66          # B_ANGLE2: the bearing of (dx, dz), in 256ths of a turn
_T_OBJSPECA = 0x78        # B_OBJSPECA: obj(uid).f[field]
_T_SYSVAR = 0x7A          # B_SYSVAR


# --- the stock DOOR FACING GATE (content.doorface computes what it tests) -----------------------------------------
#: The gate's let AFTER its variable, token for token (disasm._expr_tokens' ``(op, value)``) -- ``V = obj(250).f[3]
#: - ANGLE2(SYSVAR[10] - obj(250).f[0], SYSVAR[11] - obj(250).f[2]) & 255``: his facing byte minus the bearing from
#: his rounded position to the exit point, wrapped to 0..255 (stock 6b8bb2d5: B_ANGLE2 at EBin.cs:1182-1192, f[3] at
#: getvobj ``case 3``, :1786-1799).
_FACE_LET_TAIL = (
    (_T_OBJSPECA, (PLAYER_UID, 3)), (_T_SYSVAR, 10), (_T_OBJSPECA, (PLAYER_UID, 0)), (_T_MINUS, None),
    (_T_SYSVAR, 11), (_T_OBJSPECA, (PLAYER_UID, 2)), (_T_MINUS, None), (_T_ANGLE2, None), (_T_MINUS, None),
    (_PUSH_CONST16, 255), (_T_AND, None), (_T_ASSIGN, None), (_T_END, None),
)


def _is_plain_var(tok) -> bool:
    """A variable read/write token (0xC0+), not the flexible_varfunc 0xD3 carved out of that space."""
    return tok[0] >= 0xC0 and tok[0] != 0xD3


def _face_gate_at(data: bytes, ins: list, k: int):
    """``(lo, hi)`` when ``ins[k-1 .. k+2]`` is the stock door facing gate, else None -- matched on the opcode and
    operand SHAPE through the disassembler's tokens, never on offsets or raw bytes:

      * ``ins[k-1]`` CalculateExitPosition (0xA4) -- immediately before the let, as at all 114 stock lets of this
        shape (83 fields, every US script scanned);
      * ``ins[k]`` the let ``V = f[3] - ANGLE2(sys10 - f[0], sys11 - f[2]) & 255`` (:data:`_FACE_LET_TAIL`), on the
        control character (uid 250), into any plain variable ``V`` (stock: always ``Map.Int16[6]``);
      * ``ins[k+1]`` ``V < lo || V > hi`` -- the same ``V``, two B_CONST literals;
      * ``ins[k+2]`` JMP_IFNOT: a failed compare jumps away, a passing one falls through toward the warp.

    ``(lo, hi)`` are the compare constants: the door fires when ``V < lo or V > hi`` (strict: B_LT's ``_v0 < t3`` and
    B_GT's ``t3 < _v0``, EBin.cs:722 / :735 at stock 6b8bb2d5) -- (48, 208) at 112 of the 114 stock lets; the other
    two, (56, 200) in 1460 and 3059, guard no warp (content.doorface.door_faced reads them as its ``window``)."""
    from .eb.disasm import instr_expr_tokens
    if k < 1 or k + 2 >= len(ins):
        return None
    a, let, cmp_, jmp = ins[k - 1], ins[k], ins[k + 1], ins[k + 2]
    if a.op != MJPOS_OP or let.op != SETVAR_EXPR_OP or cmp_.op != SETVAR_EXPR_OP or jmp.op != _JMP_FALSE:
        return None
    lt = instr_expr_tokens(data, let)[0]
    if len(lt) != 1 + len(_FACE_LET_TAIL) or not _is_plain_var(lt[0]) or tuple(lt[1:]) != _FACE_LET_TAIL:
        return None
    v = lt[0]
    ct = instr_expr_tokens(data, cmp_)[0]
    if (len(ct) != 8 or ct[0] != v or ct[1][0] != _PUSH_CONST16 or ct[2] != (_T_LT, None) or ct[3] != v
            or ct[4][0] != _PUSH_CONST16 or ct[5] != (_T_GT, None) or ct[6] != (_T_OROR, None)
            or ct[7] != (_T_END, None)):
        return None
    return int(ct[1][1]), int(ct[4][1])


def _face_gates(eb, entry) -> dict:
    """``{offset of a Field() in the entry's tag 2: [lo, hi]}`` -- each warp a stock DOOR FACING GATE
    (:func:`_face_gate_at`) in that same tag 2 guards: the block the gate's JMP_IFNOT falls through to -- entered
    ONLY by that fall-through -- dominates the ``Field()`` (``eb.cfg.FuncFlow``), so every path to the warp passed
    the compare. A warp the gate does not guard is left out: 10 stock class-2 gateways (203 e4, 619 e7, ...) gate
    only one of their warp branches, the others ride a branch the story or the arrival picks.

    Scope, measured against the facing census (a control-flow classification of every region of all 818 US
    scripts, done independently of this matcher): every stock gate sits in the region's OWN tag 2, right after
    its CalculateExitPosition, so this reads nothing else -- and it marks exactly the 107 ``Field()`` sites the
    census found gated by this idiom, no other. Of the census's 102 "class 2" gateways, 100 get a gated
    :func:`scan_gateways` row; the other two (707 e7, 2152 e5) leave only to the world map, and scan_gateways lists
    ``Field()`` warps alone. NOT matched, by design: a gate in a function tag 2 calls (the census found none on a
    region; 2364 e6's scripted door runs the idiom from e7's tag 22), a warp in a called function (the gate would
    guard the call, not the ``Field()``), the class-3 FIXED facing windows (``f[3] > LO && f[3] < HI`` -- the
    Lindblum cab / castle-lift doors, most of them Confirm doors in tag 2 or tag 3) and bearings to a constant
    point or an object. A function the control-flow layer cannot analyse (``CfgError``) claims no gate."""
    from .content.region import RANGE_TAG          # the tread function; local: content imports reach this module
    func = entry.func_by_tag(RANGE_TAG)
    if func is None:
        return {}
    ins = list(eb.instrs(func))
    sites = [(ins[k + 2], w) for k in range(1, len(ins) - 2)
             if ins[k - 1].op == MJPOS_OP and (w := _face_gate_at(eb.data, ins, k)) is not None]
    if not sites:
        return {}
    from .eb.cfg import CfgError, FuncFlow
    try:
        flow = FuncFlow.build(eb.data, func.abs_start, func.abs_end)
    except CfgError:
        return {}
    out = {}
    for jmp, (lo, hi) in sites:
        g = flow.block_at(jmp.end)
        if g is None or flow.blocks[g].preds != [flow.block_at(jmp.off)]:
            continue                                   # the pass side is also entered some other way: not a guard
        guarded = set(flow.dominated_by(g))
        for i in ins:
            if i.op == FIELD_OP and flow.block_at(i.off) in guarded:
                out.setdefault(i.off, [lo, hi])
    return out


def _glob_var_token(data: bytes, off: int):
    """If ``data[off]`` is a GLOBAL bool var token, return ``(glob_idx, token_len)``; else None.
    0xC4 -> (data[off+1], 2);  0xE4 -> (u16le, 3). MAP bools (0xC5/0xE5) and everything else -> None."""
    if off >= len(data):
        return None
    b = data[off]
    if b == GLOB_BOOL_SHORT and off + 1 < len(data):
        return (data[off + 1], 2)
    if b == GLOB_BOOL_LONG and off + 2 < len(data):
        return (data[off + 1] | (data[off + 2] << 8), 3)
    return None


def _expr_offsets(eb):
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == 0x05:            # EXPR statement -> the byte after is the var token
                    yield ins.off


def scan_flags_set(eb_bytes) -> list:
    """GLOB flag WRITES. Pattern ``05 <glob-var> 7D <i16> <2C|3F> 7F`` (set / or-assign). Returns
    sorted-unique ``[(glob_idx, op)]`` with op in {'set', 'or'}. Round-trips region.set_var/or_var."""
    eb = EbScript.from_bytes(eb_bytes)
    d = eb.data
    out = set()
    for off in _expr_offsets(eb):
        tok = _glob_var_token(d, off + 1)
        if tok is None:
            continue
        idx, vlen = tok
        p = off + 1 + vlen
        if p + 4 < len(d) and d[p] == _PUSH_CONST16 and d[p + 3] in (_T_ASSIGN, _T_OR_ASSIGN) and d[p + 4] == _T_END:
            out.add((idx, "set" if d[p + 3] == _T_ASSIGN else "or"))
    return sorted(out)


def scan_required_flags(eb_bytes) -> list:
    """GLOB flag READS that drive a conditional jump (general if-block, ANY body length). Pattern
    ``05 <glob-var> [0E] 7F <02|03> <skip:i16> ...``. Returns sorted-unique ``[(glob_idx, require_set)]``
    (require_set = the flag state that lets the guarded block run). Catches region.flag_gate as a special case."""
    eb = EbScript.from_bytes(eb_bytes)
    d = eb.data
    out = set()
    for off in _expr_offsets(eb):
        tok = _glob_var_token(d, off + 1)
        if tok is None:
            continue
        idx, vlen = tok
        p = off + 1 + vlen
        negated = p < len(d) and d[p] == _T_NOT
        if negated:
            p += 1
        if p + 1 >= len(d) or d[p] != _T_END:
            continue
        jmp = d[p + 1]
        if jmp not in (_JMP_FALSE, _JMP_TRUE):
            continue
        require_set = (jmp == _JMP_TRUE and not negated) or (jmp == _JMP_FALSE and negated)
        out.add((idx, require_set))
    return sorted(out)


def scan_edge_flag_gates(eb_bytes) -> list:
    """STRICT kit-prologue gate ``05 <glob-var> 7F <02|03> 01 00 04`` (skip=1 + RETURN=0x04) -- the exact
    shape region.flag_gate emits. Returns ``[(glob_idx, require_set)]``. (Use scan_required_flags for the
    general real-field form; this is the round-trip self-test target.)"""
    eb = EbScript.from_bytes(eb_bytes)
    d = eb.data
    out = set()
    for off in _expr_offsets(eb):
        tok = _glob_var_token(d, off + 1)
        if tok is None:
            continue
        idx, vlen = tok
        p = off + 1 + vlen
        if (p + 4 < len(d) and d[p] == _T_END and d[p + 1] in (_JMP_FALSE, _JMP_TRUE)
                and d[p + 2] == 0x01 and d[p + 3] == 0x00 and d[p + 4] == _RETURN):
            out.add((idx, d[p + 1] == _JMP_TRUE))
    return sorted(out)
