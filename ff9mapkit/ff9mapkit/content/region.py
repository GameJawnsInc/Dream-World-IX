"""General conditional region triggers + the field-script flag/expression primitives.

This is the kit's first *authored-logic* injector. Every other content module stamps a canned
block (an exit, an NPC, an encounter); this one builds a region whose ``_Range`` trigger runs a
flag-gated body you compose -- the reusable primitive behind multi-camera switch zones (see
:mod:`ff9mapkit.content.camera`) and, by the same shape, chests / story flags / one-shot events
(``if (!done) { give...; set done = 1 }``).

Everything here is grounded BYTE-FOR-BYTE in real FF9 field bytecode -- decoded from the camera
switch regions of Gargan Roo/Passage (``evt_gargan_gr_lef_0``) + the field-109 exit region. The
field event "expression" sub-language (opcode ``0x05``) is a little RPN stack terminated by ``0x7F``:

    push a variable :  <class> <idx>            class 0xD5 = GlobUInt8, 0xC5 = GlobBool
    push a constant :  0x7D <i16>
    operators       :  0x0E = logical NOT, 0x20 = '==', 0x2C = '=' (assign)
    end             :  0x7F

So ``set V = k``  -> ``05 <cls> <idx> 7D <k:i16> 2C 7F``
   ``if (V)``     -> ``05 <cls> <idx> 7F``            (truthy)
   ``if (!V)``    -> ``05 <cls> <idx> 0E 7F``
   ``if (V == k)``-> ``05 <cls> <idx> 7D <k:i16> 20 7F``

Control flow uses two relative jumps whose operand is the byte length of the block they skip:
``0x02`` = jump-if-FALSE (the ``if`` skip), ``0x03`` = jump-if-TRUE (used by ``ifnot``). A region
entry is engine type ``1`` with an Init func (tag 0 = ``SetRegion`` polygon) and a Range func
(tag 2 = the trigger body, which only runs while ``usercontrol == 1``).
"""

from __future__ import annotations

import struct

from ..eb import EbScript, edit, opcodes
from ..eb import model as _model

# --- expression var classes (the engine's variable scopes) ---
# A var token byte = 0xC0 | (VariableType << 2) | VariableSource (EBin.getVarOperation). CRITICAL: the
# SOURCE decides PERSISTENCE -- Global (src 0) reads/writes the SAVE-BACKED gEventGlobal (survives
# field reloads); Map (src 1) is a PER-FIELD array WIPED on every field load. (HW's naming is
# inverted: HW "GenBool" = engine Global = persistent; HW "GlobBool" = engine Map = transient.)
GLOB_BOOL = 0xC4      # Global + Bit  -> SAVE-PERSISTENT bool (story flags, chest "once", etc.)
MAP_BOOL = 0xC5       # Map + Bit     -> transient per-field bool (resets on reload; rarely what you want)
GLOB_UINT8 = 0xD5     # Map + Byte    -> transient byte (the camera-switch flag; reset per load by design)
GLOB_BYTE = 0xD4      # Global + Byte -> SAVE-BACKED single byte: writes ONLY gEventGlobal[idx] (one byte),
                      # unlike GLOB_UINT16 which spans [idx, idx+1] and zeroes the neighbour. The engine
                      # reads e.g. the Pandemonium lift-config bytes 361/362 this way (token 0xF4 =
                      # 0xD4 | the long-index bit). Use this to seed ONE byte without clobbering the next.
GLOB_UINT16 = 0xDC    # Global + UInt16 -> save-backed 16-bit word. Read via the EXPRESSION path it is
                      # UNSIGNED (0..65535, no sign-extension -- EBin.GetVariableValueInternal), so it
                      # holds a choice availability mask without the 0xFFFF->-1 sign trap of a literal.
MAP_INT16 = 0xD9      # Map + Int16 -> transient SIGNED 16-bit (wiped per field load). The navigable
                      # ladder's per-frame climb-target scratch (field 706 uses MAP.I16[2]); re-derived
                      # from the player's height every frame so its transient value never matters.
                      # The index is a BYTE OFFSET (I16[k] = bytes k..k+1), so two live Int16s must sit
                      # >= 2 apart -- I16[3] and I16[4] share byte 4. tests/test_mapvar_layout.py.
MAPVAR_BYTES = 80     # EventContext.mapvar = new Byte[80]: every Map var's bytes must land below this
GLOB_INT16 = 0xD8     # Global + Int16. Idx 2 (D8:2) is the engine's ARRIVAL-ENTRANCE var: set it right
                      # before Field()/WorldMap() and the destination field's player-init switches on it.
VAR_CLASSES = {"glob_bool": GLOB_BOOL, "map_bool": MAP_BOOL, "glob_uint8": GLOB_UINT8, "glob_byte": GLOB_BYTE}

# A scratch word high in gEventGlobal (byte offset; vars index BYTES, bits index BITS -- so byte 2040
# is bits 16320+, clear of base-game vars [low offsets] AND the kit's safe-band bit-flags [bytes ~1100]).
# Rebuilt every time a choice opens (set_var -> or_var), so its transient value never matters across
# opens; F10's gEventGlobal reset is harmless to it.
MASK_SCRATCH_IDX = 2040

# --- expression opcodes / tokens ---
EXPR_OP = 0x05        # expression statement (its single operand is a token stream)
T_CONST = 0x7D        # 0x7D <i16>
T_CONST4 = 0x7E       # 0x7E <4 bytes>: a longer constant, of which the engine keeps 26 bits with their sign
T_NOT = 0x0E
T_EQ = 0x20
T_ASSIGN = 0x2C       # B_LET ('=')
T_OR_ASSIGN = 0x3F    # B_OR_LET ('|='); real-field verified (Dali/Storage 407: `VAR |= 2` = 05 .. 3F 7F)
T_LT = 0x18           # B_LT ('<')
T_ITEMCOUNT = 0x64    # GetItemCount: unary fn token -- pops an item-id const, pushes the held count
                      # (real-field verified, Dali/Storage 407 chest guard `GetItemCount(236) < 99`)
T_SYSVAR = 0x7A       # push GetSysvar(<code>) -- EBin.B_SYSVAR (122); reads the next byte as the code
T_END = 0x7F

# Arithmetic / comparison / input operator tokens -- the engine's binary-op opcodes, verified
# byte-for-byte against field 706's navigable vine climb (see content.ladder.navigable_climb_body).
T_MULT = 0x11         # B_MULT '*'
T_DIV = 0x12          # B_DIV  '/'
T_MOD = 0x13          # B_MOD  '%'  (the ladder anim window: (animFrame+1) % frames)
T_PLUS = 0x14         # B_PLUS '+'
T_MINUS = 0x15        # B_MINUS '-'
T_GT = 0x19           # B_GT '>'
T_LE = 0x1A           # B_LE '<='
T_GE = 0x1B           # B_GE '>='
T_NE = 0x21           # B_NE '!=' (the mognet slot checks; the tent's not-KO'd guard)
# Party-member stat readers -- unary fn tokens: each pops a party-SLOT index (0..7) and pushes that
# member's stat. A slot the party doesn't hold reads 0, which is why the donor's `CURHP(slot) != 0`
# guard doubles as both "not KO'd" and "slot occupied" (content.savepoint.tent_rest_body).
T_CURHP = 0x52        # B_CURHP
T_MAXHP = 0x53        # B_MAXHP
T_CURMP = 0x6E        # B_CURMP
T_MAXMP = 0x6F        # B_MAXMP
T_ANDAND = 0x27       # B_ANDAND '&&'
T_OROR = 0x28         # B_OROR '||'
T_KEY = 0x59          # B_KEY: pop a button-mask const, push (mask & held-inputs ? 1 : 0) -- HELD input
T_KEYON = 0x4F        # B_KEYON: pop a button-mask const, push (mask & pressed-THIS-FRAME ? 1 : 0) -- the
                      # press EDGE. The ATE "press SELECT" trigger (field 552 [11667]: `1 B_KEYON` with
                      # SELECT=EventInput.Select=1u). Edge (not held) so one tap = one open.
T_OBJVAR = 0x78       # B_OBJSPECA: read an object var -> 78 <uid> <field> (uid 255 = self)

# Field-event input button masks (EventInput.cs): the const a B_KEY/B_KEYON token tests against.
KEY_SELECT = 1        # EventInput.Select (1u) -- the ATE menu trigger
KEY_START = 8         # EventInput.Start (8u)

# A few useful system-variable codes (EventEngine.GetSysvar switch): 2 = usercontrol
# (IsMovementEnabled), 9 = ETb.GetChoose() = the index the player picked in the last choice window.
SYSVAR_USERCONTROL = 2
SYSVAR_GIL = 6            # the party's gil
SYSVAR_MES_SIGNAL = 8     # ETb.gMesSignal -- the text->script clock (SetDialogProgression / [SIGL]/[INCS])
SYSVAR_CHOICE = 9

# The one-way STAY-LOCKED latch (MAP bool; movement survey 3): stock's own index 156 -- "never
# re-grant control this session" (44 stock fields: the Festival timeout, the Alexandria escape).
# Set-only; the MAP array resets on field load, so the latch is per-visit by construction. Kit
# consumers: `[cutscene] stay_locked` sets it; the Main_Reinit grant gate honors it (reinit.py).
# Using stock's index means kit content added to a verbatim fork composes with the donor's own
# macro semantics (the donor's enable macro tests the same bit).
STAY_LOCKED_IDX = 156
JMP_FALSE = 0x02      # jump-if-false  02 <skip:i16>
JMP_TRUE = 0x03       # jump-if-true   03 <skip:i16>
SETREGION_OP = 0x29
REGION_ENTRY_TYPE = 1
RANGE_TAG = 2         # the player-in-region (tread) trigger func -- runs EVERY frame in the quad
INTERACT_TAG = 3      # the press-action-while-in-quad func -- fires on the action button (a lever/sign)


def _cls(var_class) -> int:
    if isinstance(var_class, str):
        return VAR_CLASSES[var_class]
    return int(var_class) & 0xFF


def _i16(v: int) -> bytes:
    return struct.pack("<h", int(v))


def _const16(var_class, v: int) -> bytes:
    """Encode a ``T_CONST`` 16-bit immediate compared against / assigned to ``var_class``. Signed for
    every class except :data:`GLOB_UINT16` (0xDC), whose engine read path is documented UNSIGNED above --
    pack that one's low 16 bits unsigned so a literal up to 65535 round-trips instead of raising. For a
    value already in -32768..32767 the two packings are byte-identical, so nothing else changes."""
    v = int(v)
    if _cls(var_class) == GLOB_UINT16:
        return struct.pack("<H", v & 0xFFFF)
    return _i16(v)


def _push_var(var_class, idx: int) -> bytes:
    """Encode a variable reference token. Index <= 0xFF -> ``<cls> <idx>``; a larger index sets the
    long-index bit (0x20) on the class byte and uses a 2-byte little-endian index, exactly as the
    engine encodes it (EBin.getVarOperation: ``index << 8``, ``| 0x20`` when index > 0xFF). This lets
    flags live high in gEventGlobal (clear of base-game flags) and still decode correctly."""
    c = _cls(var_class)
    if 0 <= idx <= 0xFF:
        return bytes([c, idx])
    if not 0 <= idx <= 0xFFFF:
        # Masking would encode a DIFFERENT variable (70000 & 0xFFFF = 4464, a real story flag), the silent
        # save-corrupter eb/opcodes.py already refuses for immediates. Refuse it here too.
        raise ValueError(f"variable index {idx} does not fit the script's 2-byte index (0-65535)")
    return bytes([c | 0x20]) + struct.pack("<H", idx)


# --- expression statements (opcode 0x05 + token stream) ---
def set_var(var_class, idx: int, value: int) -> bytes:
    """``set VAR = value`` -> ``05 <var> 7D <value:i16> 2C 7F``."""
    return (bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_CONST]) + _const16(var_class, value)
            + bytes([T_ASSIGN, T_END]))


FIELD_ENTRANCE_IDX = 2     # D8:2 = the arrival-entrance var the next Field()/WorldMap() arrives through


def set_field_entrance(ent: int) -> bytes:
    """``D8:2 = ent`` -- set the entrance the next ``Field()``/``WorldMap()`` arrives through (the
    destination field's player-init switches on it to place the player). ``05 D8 02 7D <ent:i16> 2C 7F``
    (verified vs field 70's warp + field 380/404/706 ladder tops)."""
    return set_var(GLOB_INT16, FIELD_ENTRANCE_IDX, ent)


def or_var(var_class, idx: int, value: int) -> bytes:
    """``VAR |= value`` -> ``05 <var> 7D <value:i16> 3F 7F`` (B_OR_LET). Used to OR a bit into a mask
    scratch (real-field verified: Dali/Storage builds its moogle-mail availability mask this way)."""
    return (bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_CONST]) + _const16(var_class, value)
            + bytes([T_OR_ASSIGN, T_END]))


def var_expr(var_class, idx: int) -> bytes:
    """A BARE variable read for use as an opcode EXPRESSION-arg (no leading ``0x05`` statement byte):
    ``<var-token> 7F``. Pass with ``arg_flags`` bit set so the engine evaluates it (``getv`` -> CalcExpr).
    Real-field verified (Dali/Storage 407: a CHOOSEPARAM arg is ``d6 09 7f`` = bare var + END)."""
    return _push_var(var_class, idx) + bytes([T_END])


def cond_truthy(var_class, idx: int) -> bytes:
    """``if (VAR)`` condition expr -> ``05 <var> 7F``."""
    return bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_END])


def cond_not(var_class, idx: int) -> bytes:
    """``if (!VAR)`` condition expr -> ``05 <var> 0E 7F``."""
    return bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_NOT, T_END])


# comparison-op tokens usable in a var-vs-const condition (the ones the roster analyzer decodes: forkreport
# `_CMP_OPS`). Keyed by a friendly name so callers don't pass raw bytes.
CMP_TOKENS = {"==": T_EQ, "<": T_LT, ">": T_GT, "<=": T_LE, ">=": T_GE}


def cond_all(conds) -> bytes:
    """One condition out of several: it holds when every one of them does."""
    first, *rest = (bytes(c)[1:-1] for c in conds)        # each without its own statement opcode and end
    return bytes([EXPR_OP]) + first + b"".join(c + bytes([T_ANDAND]) for c in rest) + bytes([T_END])


def cond_cmp(var_class, idx: int, value: int, op: str = "==") -> bytes:
    """``if (VAR <op> value)`` condition expr -> ``05 <var> 7D <value:i16> <cmp> 7F``. ``op`` is one of
    :data:`CMP_TOKENS` (``== < > <= >=``). This is the general form the roster/scenario gates read + write --
    e.g. ``cond_cmp(GLOB_UINT16, 0, 2600, ">=")`` is ``ScenarioCounter >= 2600``, the exact byte shape
    ``forkreport._sc_cond`` decodes (so an authored gate round-trips through the reader)."""
    try:
        cmp = CMP_TOKENS[op]
    except KeyError:
        raise ValueError(f"unknown comparison {op!r} -- use one of {sorted(CMP_TOKENS)}")
    return (bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_CONST]) + _const16(var_class, value)
            + bytes([cmp, T_END]))


def cond_eq(var_class, idx: int, value: int) -> bytes:
    """``if (VAR == value)`` condition expr -> ``05 <var> 7D <value:i16> 20 7F``."""
    return cond_cmp(var_class, idx, value, "==")


def cond_item_count_lt(item_id: int, limit: int = 99) -> bytes:
    """``if (GetItemCount(item) < limit)`` condition expr -> ``05 7D <item:i16> 64 7D <limit:i16> 18 7F``.
    The FF9 treasure-chest space guard: don't open/give if the player can't carry it (default cap 99).
    Real-field verified (Dali/Storage 407: ``05 7d ec 00 64 7d 63 00 18 7f`` = ``GetItemCount(236) < 99``)."""
    return (bytes([EXPR_OP, T_CONST]) + _i16(item_id) + bytes([T_ITEMCOUNT, T_CONST])
            + _i16(limit) + bytes([T_LT, T_END]))


def push_sysvar(code: int) -> bytes:
    """A system-variable read token: ``7A <code>`` -> push ``GetSysvar(code)`` (EBin.B_SYSVAR). The
    movement gate is exactly this for code 2 (``05 7A 02 7F`` = IsMovementEnabled), so it's proven."""
    return bytes([T_SYSVAR, code & 0xFF])


def obj_var(uid: int, field: int) -> bytes:
    """An object-variable read token: ``78 <uid> <field>`` (uid 255 = self / the current object).
    getvobj field codes: 0=X, 1=world-Y-up (=-pos.y), 2=Z, 3=angle, 4=flags, 5=uid, 6=level,
    7=animFrame. Verified vs field 706's vine climb (``78 FF 01`` = self world-Y, ``78 FF 07`` =
    self animFrame)."""
    return bytes([T_OBJVAR, uid & 0xFF, field & 0xFF])


def cond_sysvar_eq(code: int, value: int) -> bytes:
    """``if (GetSysvar(code) == value)`` condition expr -> ``05 7A <code> 7D <value:i16> 20 7F``.

    With ``code`` = :data:`SYSVAR_CHOICE` (9) this is the dialogue-choice test: branch on which row the
    player picked in the preceding choice window (``ETb.GetChoose()``)."""
    return bytes([EXPR_OP]) + push_sysvar(code) + bytes([T_CONST]) + _i16(value) + bytes([T_EQ, T_END])


def cond_ate_select(avail_class, avail_idx: int, select_mask: int = KEY_SELECT) -> bytes:
    """The real ATE menu-open gate, byte-for-byte as field 552 [11667]:
    ``if ( usercontrol==1  AND  <avail>==1  AND  B_KEYON(SELECT) )``.

    RPN: ``usercontrol==1 , <avail>==1 , && , (SELECT B_KEYON) , &&``. Returns the full condition expr
    (``EXPR_OP ... T_END``) for :func:`if_block`. ``<avail>`` is the author's own availability flag (set
    in Main_Init alongside ``ATE(mode)``), so the menu opens ONLY while the ATE is offered and the player
    taps SELECT this frame. Decoded from the Lindblum Main-St hub (Small-Town Knight ATE)."""
    toks = (push_sysvar(SYSVAR_USERCONTROL) + bytes([T_CONST]) + _i16(1) + bytes([T_EQ])
            + _push_var(avail_class, avail_idx) + bytes([T_CONST]) + _i16(1) + bytes([T_EQ])
            + bytes([T_ANDAND])
            + bytes([T_CONST]) + _i16(select_mask) + bytes([T_KEYON])
            + bytes([T_ANDAND]))
    return bytes([EXPR_OP]) + toks + bytes([T_END])


# --- control flow ---
# 'ifnot (IsMovementEnabled) { return }' -- the verbatim region-trigger prologue (gates the body on
# usercontrol, exactly like every real exit/switch region). 7a 02 = IsMovementEnabled builtin.
MOVEMENT_GATE = bytes([EXPR_OP, 0x7A, 0x02, T_END, JMP_TRUE, 0x01, 0x00, opcodes.RETURN[0]])


JMP_UNCOND = 0x01    # the undocumented UNCONDITIONAL relative jump (operand = signed i16 skip), CLAUDE.md s7.
                     # The engine is uniformly IP-relative, so 0x01 <i16> skips <i16> bytes unconditionally --
                     # the hop the two-arm if/else uses to jump over the else-body after the then-body.


def jump(skip: int) -> bytes:
    """An unconditional relative jump over ``skip`` bytes -> ``01 <skip:i16>``."""
    return bytes([JMP_UNCOND]) + _i16(skip)


def field_to_var(var_class, idx: int) -> bytes:
    """``Field(<VAR>)`` -- the COMPUTED field warp: opcode 0x2B with its argFlag bit set, the destination
    read from a variable through the engine's expression path. Engine mechanism (pinned 6b8bb2d5):
    ``EventEngine.getv2()`` checks a per-op argFlag byte -- bit N set means operand N is an RPN expression
    run through ``eBin.CalcExpr()`` instead of an i16 literal (EventEngine.cs:1341-1353). This is how real
    fields do computed-id warps (the thing grep can't see); the kit's disasm/cmdasm already round-trip the
    argFlag lane, so :func:`ff9mapkit.eb.disasm.read_code` decodes this emission byte-exactly. Like a
    literal ``Field()``, it TRANSITIONS AWAY -- it must be the last reachable thing on its path."""
    return bytes([0x2B, 0x01]) + _push_var(var_class, idx) + bytes([T_END])


def if_block(cond: bytes, body: bytes) -> bytes:
    """``if (cond) { body }`` -> cond + ``02 <len(body):i16>`` (jump-if-false past body) + body."""
    return cond + bytes([JMP_FALSE]) + _i16(len(body)) + body


def if_else(cond: bytes, then_body: bytes, else_body: bytes) -> bytes:
    """``if (cond) { then_body } else { else_body }`` -- the explicit TWO-ARM branch.

    Emits ``cond + 02 <len(then)+3> + then_body + 01 <len(else)> + else_body``: the JMP_FALSE skips the
    then-body AND the 3-byte unconditional hop (landing on else); when cond is true the then-body runs and
    the hop jumps over else. Byte-grounded on the real treasure-chest Init pose branch (fields 200/407:
    ``05{flag} 02 <7> SetStandAnimation(open) 01 <4> SetStandAnimation(closed)`` -- the savable open/closed
    pose). The kit had only single-jump ``if_block``/``if_not_block``; this is the missing else arm."""
    hop = jump(len(else_body))
    return cond + bytes([JMP_FALSE]) + _i16(len(then_body) + len(hop)) + then_body + hop + else_body


def if_not_block(cond: bytes, body: bytes) -> bytes:
    """``if (!cond) { body }`` -> cond + ``03 <len(body):i16>`` (jump-if-TRUE past body) + body."""
    return cond + bytes([JMP_TRUE]) + _i16(len(body)) + body


T_POST_MINUS = 0x05   # B_POST_MINUS -- the `VAR--` postfix form (`05 <var> 05 7F`); B_POST_PLUS is 0x04,
                      # real-field verified as the mognet counter's Byte[1032]++ (mognet.py:102)


def dec_var(var_class, idx: int) -> bytes:
    """``VAR--`` -> ``05 <var> 05 7F`` (B_POST_MINUS). The loop-counter decrement stock's own guarded
    spin-waits use (``set VAR_GlobUInt8_29--`` in the HW rendering)."""
    return bytes([EXPR_OP]) + _push_var(var_class, idx) + bytes([T_POST_MINUS, T_END])


def while_block(cond: bytes, body: bytes) -> bytes:
    """``while (cond) { body }`` -- the kit's first BACKWARD-jumping construct.

    Emits ``cond + 02 <len(body)+3> + body + 01 <-(whole loop):i16>``: the jump-if-false clears both
    the body and the back-hop, and the unconditional hop returns to the top of ``cond``.

    ⚠ The two jump ops differ in SIGNEDNESS and it is load-bearing here: ``0x02`` (JMP_IFNOT) reads
    its operand UNSIGNED via ``getUShortIP``, so it can only ever jump FORWARD, while ``0x01`` (JMP)
    reads a SIGNED int16 -- which is why the loop's return hop must be the unconditional op and why
    a loop body over 32767 bytes cannot be encoded (raised as a ValueError rather than silently
    wrapping into a forward jump)."""
    span = len(cond) + 3 + len(body) + 3          # cond + exit-hop + body + the back-hop
    if span > 32767:
        raise ValueError(f"while_block body too large to encode a backward jump ({span} bytes > 32767)")
    return cond + bytes([JMP_FALSE]) + _i16(len(body) + 3) + body + jump(-span)


def guarded_call(guards, body: bytes) -> bytes:
    """Wrap ``body`` (typically a 3-byte ``InitObject``) in CALL-SITE guards -- the stock story-gating
    idiom. ``guards`` = iterable of ``(cond_bytes, proceed_when_true)``; the body runs only while every
    guard holds (guards compose as nested if-blocks, evaluated in order).

    ⚠ THE OBJECT-INIT GATE LAW (in-game proven 2026-07-12, the invisible-innkeeper bisect): an object
    whose Init RETURNS BEFORE ``SetModel``/``CreateObject`` loads PERMANENTLY HIDDEN when the gate
    passes -- instantiated, positioned, interactable (talk/walk fine), but its mesh never renders.
    Stock FF9 never executes that path (18688 real Init funcs, ZERO early-return-before-SetModel);
    real fields gate story-dependent objects at the CALL SITE (``if (SC...) { InitObject(slot) }`` in
    Main_Init -- exactly what ``forkreport.roster_by_beat`` symbolically evaluates) or spawn-then-move
    -away. So: gate the ACTIVATION with this helper, never the object's own Init."""
    out = bytes(body)
    for cond, when_true in reversed(list(guards)):
        out = (if_block if when_true else if_not_block)(bytes(cond), out)
    return out


def flag_gate(var_class, idx: int, *, require_set: bool = True) -> bytes:
    """A story-flag PROLOGUE: ``ifnot (flag matches) { return }``. Prepend it to a CODE/REGION/TALK
    function so it only proceeds when the flag is in the required state. ``require_set`` True ->
    proceed only when the flag is SET; False -> only when CLEAR. Same shape as :data:`MOVEMENT_GATE`
    (push flag, conditional jump over an early ``return``).

    ⚠ NEVER prepend this to an OBJECT's Init (tag 0): see the OBJECT-INIT GATE LAW on
    :func:`guarded_call` -- gate the ``InitObject`` call site instead."""
    cond = cond_truthy(var_class, idx)               # pushes the flag's truth
    jmp = JMP_TRUE if require_set else JMP_FALSE      # skip the 'return' when the flag is in-state
    return cond + bytes([jmp]) + _i16(1) + opcodes.RETURN


# --- region entry assembly ---
def set_region(points) -> bytes:
    """``SetRegion`` polygon op: ``29 00 <count> <(x,z) i16 pairs>``. 4 convex corners is the
    real-field norm (the engine's IsInQuad fans consecutive triplets; a convex quad is safe)."""
    pts = [tuple(p) for p in points]
    if len(pts) < 3:
        raise ValueError("a region needs at least 3 points")
    out = bytes([SETREGION_OP, 0x00, len(pts) & 0xFF])
    for x, z in pts:
        out += _i16(x) + _i16(z)
    return out


def gated_set_region(zone, var_class, idx: int) -> bytes:
    """An Init body that defines the region quad ONLY while flag ``idx`` is CLEAR (else nothing) + a
    return. So a spent one-shot trigger sets up no quad on a later visit -> no leftover interaction
    prompt / tread. ``if (flag) skip SetRegion`` == :func:`if_not_block` over :func:`cond_truthy`."""
    return if_not_block(cond_truthy(var_class, idx), set_region(zone)) + opcodes.RETURN


def pack_entry_funcs(funcs, *, entry_type: int = REGION_ENTRY_TYPE) -> bytes:
    """A type-1 (region) entry from ``[(tag, body), ...]`` -- or any entry type via ``entry_type`` (an NPC
    object's, a carried entry's own). One call into the layout's owner, :func:`ff9mapkit.eb.model.pack_entry`;
    every content injector serializes its entries here."""
    return _model.pack_entry(entry_type, funcs)


def build_region_entry(zone, range_body: bytes, *, init_extra: bytes = b"", tag: int = RANGE_TAG,
                       init_body: bytes | None = None, bubble: bool = False, bubble_gate: bytes = b"") -> bytes:
    """Assemble a type-1 region entry: Init (tag 0 = SetRegion(zone) + ``init_extra``; return) + a
    trigger func at ``tag`` (default :data:`RANGE_TAG` 2 = tread, every frame in the quad;
    :data:`INTERACT_TAG` 3 = press-action-in-quad, a lever/sign). ``init_extra`` runs once on field
    load (when InitRegion arms the region) -- e.g. a ``set flag = 0`` to re-arm a once-per-visit
    tread trigger each visit. ``init_body`` overrides the Init body entirely (e.g.
    :func:`gated_set_region` for a one-shot trigger that vanishes once spent). ``bubble_gate`` (raw bytes, run before
    the Bubble) can return early -- a spent one-shot lever drops its "!" the moment it is spent, not on the next visit."""
    ib = init_body if init_body is not None else (set_region(zone) + init_extra + opcodes.RETURN)
    funcs = [(0, ib), (tag, range_body)]
    if bubble:
        # the "!" prompt for a PRESS region (tag 3): a tag-2 tread companion arms Bubble(1) every
        # frame the player stands in the quad -- the save-moogle cask's exact shape
        # (savepoint.savepoint_region, in-game proven). Bubble is a per-frame POLL (EIcon.PollFIcon),
        # so leaving the quad clears it with no explicit Bubble(0). Meaningless on a tread region
        # (tag 2 IS the trigger there) -- callers gate on tag == INTERACT_TAG.
        funcs = [(0, ib), (RANGE_TAG, MOVEMENT_GATE + bytes(bubble_gate) + opcodes.bubble(1) + opcodes.RETURN),
                 (tag, range_body)]
    return pack_entry_funcs(funcs)


def prepend_range_gate(data, slot: int, gate_bytes: bytes) -> bytes:
    """Insert ``gate_bytes`` at the start of the region in ``slot``'s Range (tag 2) function, so the
    trigger only runs when the gate passes. Safe via :func:`edit.insert_bytes`: Range is the entry's
    LAST function, so the gate just becomes its first bytes and no func-table ``fpos`` needs fixing
    (``insert_bytes`` itself refuses otherwise; the check below just names the region)."""
    eb = EbScript.from_bytes(data)
    rng = eb.entry(slot).func_by_tag(RANGE_TAG)
    if rng is None:
        raise ValueError(f"entry {slot} has no Range (tag {RANGE_TAG}) to gate")
    if rng.abs_end != eb.entry(slot).abs_end:
        raise ValueError(f"Range is not the last function of entry {slot}; cannot prepend safely")
    return edit.insert_bytes(data, rng.abs_start, gate_bytes)


def inject_region(data, zone, range_body: bytes, *, slot: int | None = None, activate: bool = True,
                  spawn_wait_n: int = 2, spawn_wait_occurrence: int = 0, init_extra: bytes = b"",
                  tag: int = RANGE_TAG, init_body: bytes | None = None, reserve_party_band: bool = False,
                  bubble: bool = False, bubble_gate: bytes = b""):
    """Append a conditional region (Init=SetRegion(zone) + ``init_extra``, Range=range_body) into a
    free slot.

    Returns ``(new_bytes, slot)``. If ``activate`` (default), the region is turned on at field load
    by overwriting a Main_Init ``Wait(n)`` filler with ``InitRegion(slot, 0)`` -- shift-free. Pass
    ``activate=False`` for a zone that another zone enables at runtime (the switch-pair toggle).
    ``init_extra`` runs in the region's Init on each load (e.g. a flag reset for once-per-visit).
    ``reserve_party_band`` (the VERBATIM-fork path): seat the region BELOW the engine's reserved
    party-character band instead of into a free slot (else it lands in an unused character slot)."""
    from . import object as _object             # local: object imports region -> avoid the top-level cycle
    entry = build_region_entry(zone, range_body, init_extra=init_extra, tag=tag, init_body=init_body,
                               bubble=bubble, bubble_gate=bubble_gate)
    out, slot = _object.seat_entry(data, entry, reserve_party_band=reserve_party_band, slot=slot)
    if activate:
        out = edit.activate(out, opcodes.init_region(slot, 0), spawn_wait_n=spawn_wait_n,
                            spawn_wait_occurrence=spawn_wait_occurrence)
    return out, slot
