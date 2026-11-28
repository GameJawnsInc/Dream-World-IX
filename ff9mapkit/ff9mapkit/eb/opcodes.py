"""Encoders for the event-script opcodes the kit emits.

A single :func:`encode` builds the exact byte sequence for an opcode + immediate operands,
following the engine's reader rules:
  * extended opcodes (>= 0x100) get a leading ``0xFF`` page byte,
  * opcodes >= 0x10 that take operands carry a 1-byte ``argFlag`` bitmask (0 = all immediate),
  * each immediate is little-endian, width per :func:`~ff9mapkit.eb.disasm.argsize`,
  * a set ``argFlag`` bit means that operand is a pre-encoded expression-token blob (``bytes``).

The named helpers below cover everything the content injectors produce. Each was checked
against the exact byte strings the original tools emitted (e.g. ``run_sound_code(0, 9)`` ==
``C5 00 00 00 09 00``; ``set_control_direction(-1, -1)`` == ``67 00 FF FF``).
"""

from __future__ import annotations

from ._optables import OP_ARG_COUNT, OP_NAMES
from .disasm import argsize

_NAME_TO_OP = {v: k for k, v in OP_NAMES.items()}


def resolve(op) -> int:
    """Accept an int opcode or a mnemonic string; return the int opcode."""
    if isinstance(op, str):
        if op not in _NAME_TO_OP:
            raise KeyError(f"unknown opcode mnemonic {op!r}")
        return _NAME_TO_OP[op]
    return op


def _imm(v: int, size: int) -> bytes:
    """Little-endian, two's-complement for negatives, in ``size`` bytes.

    STRICT (same contract as ``binutils.pu16``): a value outside the field's signed-OR-unsigned
    window raises instead of wrapping into a plausible-looking operand. The mask itself is
    INTENTIONAL -- it is the two's-complement encoding of an already-accepted negative, not a
    truncation. The window is deliberately the union of both signednesses: the operand tables carry
    a width, not a signedness, and both readings are legitimate per opcode (a coordinate is signed,
    a model id unsigned)."""
    if size <= 0:
        return b""
    if not -(1 << (8 * size - 1)) <= v < (1 << (8 * size)):
        raise ValueError(f"immediate {v} does not fit {size} byte(s) (signed or unsigned) — "
                         f"masking it would silently encode a different operand")
    return (v & ((1 << (8 * size)) - 1)).to_bytes(size, "little")


def encode(op, *args, arg_flags: int = 0) -> bytes:
    """Encode one instruction. ``args`` are ints (immediates) or, for set arg_flags bits, bytes."""
    op = resolve(op)
    if op < len(OP_ARG_COUNT) and OP_ARG_COUNT[op] < 0:
        raise ValueError(f"opcode 0x{op:02X} has a variable operand count; encode it explicitly")
    head = bytes([0xFF, op & 0xFF]) if op >= 0x100 else bytes([op])
    argc = OP_ARG_COUNT[op] if op < len(OP_ARG_COUNT) else 0
    body = bytearray()
    if op >= 0x10 and argc != 0:
        body.append(arg_flags & 0xFF)
    for i, a in enumerate(args):
        if arg_flags & (1 << i):
            body += bytes(a)               # pre-encoded expression operand
        else:
            body += _imm(int(a), argsize(op, i))
    return head + bytes(body)


# --- init/dispatch (entry activators) ---
def init_code(slot: int, arg: int = 0) -> bytes:   # 0x07
    return encode(0x07, slot, arg)


def init_region(slot: int, arg: int = 0) -> bytes:  # 0x08
    return encode(0x08, slot, arg)


def run_script_sync(level: int, uid: int, tag: int) -> bytes:   # 0x14 (REQEW) argsize [1,1,1]
    """RunScriptSync(level, uid, tag): run function ``tag`` on the object with this UID and WAIT for it
    to return (the engine's REQEW; targets by UID via GetObjUID). The FF9 ladder idiom: a region calls
    ``RunScriptSync(2, 250, <climb_tag>)`` to run the PLAYER's (UID 250) climb function in the player's
    own context (so its moves move the player), synchronously. Decoded from Treno/Residence's real
    ladder. A director also uses this to drive an NPC's choreography function -- which then runs while
    the NPC is 'running' (so its animations advance, unlike code spliced into the NPC's Init); real
    cutscenes use ``level`` 2."""
    return encode(0x14, level, uid, tag)


def run_script(level: int, uid: int, tag: int) -> bytes:       # 0x12 (REQSW) argsize [1,1,1]
    """RunScript(level, uid, tag): run function ``tag`` on the object with this UID and CONTINUE (the callee
    runs concurrently in its own context). Blocks only until the callee's entry script-level is free. The
    multi-actor conductor's lever for an animated WALK on another actor (base ``Walk`` acts on gExec, so the
    walk must run INSIDE the actor)."""
    return encode(0x12, level, uid, tag)


def run_script_async(level: int, uid: int, tag: int) -> bytes:  # 0x10 (REQ) argsize [1,1,1]
    """RunScriptAsync(level, uid, tag): run function ``tag`` on the object with this UID, fire-and-return.
    The conductor's parallel fan-out (start several actors at once)."""
    return encode(0x10, level, uid, tag)


def run_shared_script(entry: int) -> bytes:                    # 0x43 (STARTSEQ) argsize [1]
    """RunSharedScript(entry): spawn a shared coroutine running ``entry`` bound to the EXECUTING object
    (uid = gExec.uid + cSeqOfs); only ONE shared script per object at a time."""
    return encode(0x43, entry)


def wait_shared_script() -> bytes:                             # 0x44 (WAITSEQ) 0 args
    """WaitSharedScript(): block until the shared script THIS object spawned (via RunSharedScript) ends.
    NB this joins only the executing object's OWN shared script -- it is not a global async barrier."""
    return encode(0x44)


# --- targeted "Ex" opcodes: drive an object BY UID (operand 0) -- a CONDUCTOR drives any actor from one
# function without a context switch. uid == the object's entry slot (sid); 250 = the control character.
# (See content/conductor.py + memory project-ff9-cutscene-multiactor; arg layout verified vs _optables.)
def window_sync_ex(uid: int, win: int, flags: int, text_id: int) -> bytes:   # 0x95 argsize [1,1,1,2]
    """WindowSyncEx(uid, win, flags, text_id): open a dialogue window attributed to the object ``uid`` (its
    tail points at that actor), blocking until dismissed. The conductor's per-actor ``say``."""
    return encode(0x95, uid, win, flags, text_id)


def window_async_ex(uid: int, win: int, flags: int, text_id: int) -> bytes:  # 0x96 argsize [1,1,1,2]
    """WindowAsyncEx(uid, win, flags, text_id): the NON-blocking twin of :func:`window_sync_ex` -- the
    window opens attributed to ``uid`` and the script runs on (close it with CloseWindow / WaitWindow,
    or let a re-issue on the same win id replace it). Stock uses it 319×; attribution still requires
    the bubble bit (flags & 128), else the engine nulls the target."""
    return encode(0x96, uid, win, flags, text_id)


def turn_instant_ex(uid: int, angle: int) -> bytes:           # 0x87 (TurnInstantEx) argsize [1,1]
    """TurnInstantEx(uid, angle): face ``angle`` INSTANTLY on object ``uid`` (0=S,64=W,128=N,192=E)."""
    return encode(0x87, uid, angle)


def timed_turn_ex(uid: int, angle: int, speed: int = 16) -> bytes:   # 0xBB argsize [1,1,1]
    """TimedTurnEx(uid, angle, speed): face ``angle`` animated on object ``uid`` (pair WaitTurnEx -- but
    avoid WaitTurnEx on a player-cloned actor: its turn anim may not complete -> hang)."""
    return encode(0xBB, uid, angle, speed)


def wait_turn_ex(uid: int) -> bytes:                          # 0xBC (WaitTurnEx) argsize [1]
    """WaitTurnEx(uid): block until object ``uid`` finishes its TimedTurnEx. Hangs on a player clone."""
    return encode(0xBC, uid)


def run_animation_ex(uid: int, anim: int) -> bytes:           # 0xBD (RunAnimationEx) argsize [1,2]
    """RunAnimationEx(uid, anim): play ``anim`` on object ``uid`` (async; pair a fixed Wait, not WaitAnimationEx)."""
    return encode(0xBD, uid, anim)


def wait_animation_ex(uid: int) -> bytes:                     # 0xBE (WaitAnimationEx) argsize [1]
    """WaitAnimationEx(uid): block until object ``uid``'s animation ends. Hangs on a player clone -> avoid."""
    return encode(0xBE, uid)


def bubble(state: int) -> bytes:                               # 0x68 (BUBBLE) argsize [1]
    """Bubble(state): show(1)/hide(0) the floating "!" action-available prompt over the player. A
    ladder/sign region shows it on tread so the player knows to press the action button."""
    return encode(0x68, state)


def ate(mode: int) -> bytes:                                   # 0xD7 (AICON) argsize [1]
    """ATE(mode): arm/hide the blinking on-field "Active Time Event / Press SELECT" prompt (engine
    ``EIcon.SetAIcon`` -> ``sAIconMode``, ``EIcon.cs:416-454``). ``mode`` is a 3-bit FLAG WORD, not an
    enum: ``>0`` = enable (``0`` = off/hide); ``&3 == 2`` = Gray banner (else Blue); ``&4`` = FORCE-show
    (draw even without user control). ``ProcessAIcon`` draws only when ``sAIconMode>0 && (mode&4 ||
    GetUserControl())``. The shipping game uses exactly 4 of the 8 combos: 1 = Blue/optional (free-roam
    hub, player has control), 6 = Gray+force = the grey UNSKIPPABLE banner (forced cutscene), 0 = clear.
    AVOID 5 (Blue+force, field 206's lone real site) -- it re-flashes the SELECT glyph during auto-play
    (use 6 for a forced scene). Verified ``d7 00 05`` = ATE(5) vs field 206. See docs/ATE_SYSTEM.md."""
    return encode(0xD7, mode)


def init_object(slot: int, arg: int = 0) -> bytes:  # 0x09
    return encode(0x09, slot, arg)


def menu(menu_id: int, sub_id: int = 0) -> bytes:             # 0x75 (Menu) argsize [1,1]
    """Menu(menu_id, sub_id): open a field menu via ``EventService.StartMenu`` -> ``FF9Menu_Command``.
    The menu enum (``EventService.cs``): 1 = name, 2 = shop, **4 + sub_id 0 = the SAVE menu**
    (``OpenSaveMenu`` -> ``SaveLoadUI.SerializeType.Save``), 5 = chocograph. ``menu(4, 0)`` is the
    functional save point, verified byte-exact (``75 00 04 00``) against the real Dali save moogle
    (field 122 entry 5 tag 3)."""
    return encode(0x75, menu_id, sub_id)


# --- flow / misc ---
def wait(n: int) -> bytes:                          # 0x22
    return encode(0x22, n)


RETURN = bytes([0x04])          # function return (level-0 return drives ExitBattleEnd)
NOP = bytes([0x00])
ENABLE_MOVE = bytes([0x2E])     # EnableMove (0 args) -- give the player control
DISABLE_MOVE = bytes([0x2D])    # DisableMove (0 args) -- lock control (cutscenes)
# The MENU lock -- suppresses the player opening the main menu (Triangle) during a scripted sequence.
# Distinct from DISABLE_MOVE (which only locks walking); real save points set BOTH while their dialogue
# is up (field 300 tag 3 at 4136, field 2919 tag 1 at 3473).
ENABLE_MENU = bytes([0xAA])     # EnableMenu (0 args)
DISABLE_MENU = bytes([0xAB])    # DisableMenu (0 args)
DEFINE_PLAYER_CHARACTER = bytes([0x2C])


def set_triangle_flag_mask(mask: int) -> bytes:     # 0x27 (BGIMASK) argsize [1]
    """Walkmesh triangle-attribute mask (``fieldmap.bgi.attributeMask``, ANDed with each triangle's
    attribute byte): **127** lifts the player-closed bit (0x80) so scripted walks (and the player) can
    cross door strips -- what stock's disable macro emits on every lock; **255** restores it. The mask is
    **0** when a field loads and on the return from a battle (FieldMap.cs:432 builds a fresh BGI_DEF; the
    255 at WalkMesh.cs:1690 is the legacy path's private mask), so strips hold only after a script sets it --
    the template's Main_Init grant and the kit's after-battle handler (content.reinit) both do."""
    return encode(0x27, mask)


# --- objects / models / animation ---
def set_model(model: int, animset: int) -> bytes:   # 0x2F  argsize [2,1]
    return encode(0x2F, model, animset)


def create_object(x: int, z: int) -> bytes:         # 0x1D  argsize [2,2]
    return encode(0x1D, x, z)


def set_stand_animation(anim: int) -> bytes:        # 0x33  argsize [2]
    return encode(0x33, anim)


def set_control_direction(x: int, y: int) -> bytes:  # 0x67 (TWIST)
    return encode(0x67, x, y)


# --- actor movement / animation / turning (cutscene "v2" steps) ---
# These all act on the EXECUTING object (gExec) -- so they're emitted into a specific NPC's own
# function (its Init choreography), where gExec == that NPC. Grounded in the engine's DoEventCode
# handlers + real cutscene scripts (e.g. Gargan/Kuja walk functions: SetWalkSpeed -> RunAnimation ->
# WaitAnimation -> InitWalk -> Walk).
def init_walk() -> bytes:                            # 0x25 (CLRDIST) 0 args
    """InitWalk(): make the following Walk synchronous (the canonical idiom; Walk also self-blocks)."""
    return encode(0x25)


def walk(x: int, z: int) -> bytes:                   # 0x23 (MOVE) argsize [2, 2]
    """Walk(x, z): walk the executing actor to world (x, z); blocks (stay()) until it arrives."""
    return encode(0x23, x, z)


def set_walk_speed(speed: int) -> bytes:             # 0x26 (MSPEED) argsize [1]
    """SetWalkSpeed(speed): set the actor's walk speed (units/frame; vanilla cutscenes use ~15)."""
    return encode(0x26, speed)


def set_walk_turn_speed(speed: int) -> bytes:        # 0x55 (MROT) argsize [1]
    """SetWalkTurnSpeed(speed): how fast the actor rotates toward its target WHILE walking (omega;
    default 16 ~= 11 deg/frame). Cranking it high (255 ~= 179 deg/frame) shrinks the turn-while-walk
    arc to ~nothing, so a Walk to a point BEHIND the actor turns and goes straight instead of orbiting
    it forever -- without the animated-turn path (TimedTurn/TurnTowardPosition) that can hang at 180."""
    return encode(0x55, speed)


def move_instant_xzy(x: int, z: int, y: int = 0) -> bytes:   # 0xA1 (POS3) argsize [2, 2, 2]
    """MoveInstantXZY: teleport the actor to world (x, z) at height y -- no walk animation.

    GOTCHA (verified from source): the engine reads ``destX=arg1; destZ=-arg2; destY=arg3`` then calls
    ``SetActorPosition(po, destX, destZ, destY)`` = ``po.x=destX; po.y=destZ; po.z=destY``. So despite
    the "XZY" name the bytecode args are (worldX, -worldY, worldZ): arg2 is the NEGATED height, arg3 is
    the world depth Z (NOT arg2). So encode (x, -y, z). Use to place an actor before a walk-in."""
    return encode(0xA1, x, -y, z)


def move_instant_ex(uid: int, x, z) -> bytes:        # 0xBF (DPOS) argsize [1, 2, 2]
    """MoveInstantEx(uid, x, z): instantly move ANOTHER object (by uid) to world (x, z) —
    x/z only, no height math (the engine re-grounds on the walkmesh). ``x``/``z`` take an
    int immediate or a pre-encoded expression blob (``exprasm.assemble(... B_EXPR_END)``).
    The fort-condor rung-3 spawn-at-feet shape, in-game proven: runtime ``InitObject`` +
    a 2-frame settle Wait + this op reading the captured position GLOBs."""
    flags = (0b010 if isinstance(x, (bytes, bytearray)) else 0) \
        | (0b100 if isinstance(z, (bytes, bytearray)) else 0)
    return encode(0xBF, uid, x, z, arg_flags=flags)


def run_animation(anim: int) -> bytes:               # 0x40 (ANIM) argsize [2]
    """RunAnimation(anim): play an animation on the executing actor (async; pair WaitAnimation)."""
    return encode(0x40, anim)


def wait_animation() -> bytes:                       # 0x41 (WAITANIM) 0 args
    """WaitAnimation(): block until the executing actor's current animation has ended."""
    return encode(0x41)


def stop_animation() -> bytes:                       # 0x42 (ENDANIM) 0 args
    """StopAnimation(): stop the current animation -> resets to idle and CLEARS the anim flags
    (afExec/afLower/afFreeze). Needed before a Walk: the engine only swaps idle->walk when moving if
    those flags are clear (ProcessEvents), and a player-cloned NPC's idle can leave afExec set, so it
    glides in the idle pose. StopAnimation first => the auto walk-anim swap fires."""
    return encode(0x42)


def turn_instant(angle: int) -> bytes:               # 0x36 (DIRE) argsize [1]
    """TurnInstant(angle): face an angle instantly (0=south, 64=west, 128=north, 192=east)."""
    return encode(0x36, angle)


def timed_turn(angle: int, speed: int = 16) -> bytes:        # 0x56 (TURN) argsize [1, 1]
    """TimedTurn(angle, speed): face an angle, animated (0=S,64=W,128=N,192=E; pair WaitTurn)."""
    return encode(0x56, angle, speed)


def turn_toward_object(uid: int, speed: int = 16) -> bytes:  # 0x51 (TURNA) argsize [1, 1]
    """TurnTowardObject(uid, speed): turn to face an object by UID (250=player), animated; pair WaitTurn."""
    return encode(0x51, uid, speed)


def turn_toward_position(x: int, z: int) -> bytes:   # 0x9B (TURNTO) argsize [2, 2]
    """TurnTowardPosition(x, z): turn the actor IN PLACE to face world (x, z), animated (uses the
    actor's turn speed). No Z-negation (uses posZ directly, like Walk). Pair with WaitTurn. Emit this
    before a Walk so the actor faces its destination first -- otherwise it ARCS toward a target behind
    it (moves at full speed while turning only ~omega/frame) and orbits a nearby point forever."""
    return encode(0x9B, x, z)


def wait_turn() -> bytes:                            # 0x50 (WAITTURN) 0 args
    """WaitTurn(): block until the executing actor's (animated) turn has finished."""
    return encode(0x50)


def set_pathing(active: int) -> bytes:               # 0xA8 (BGI) argsize [1]
    """SetPathing(active): enable(1)/disable(0) the actor's walkmesh collision. MoveInstantXZY
    DISABLES it (so a teleport off the mesh doesn't snap back); call SetPathing(1) after to re-enable
    it before walking (the real walk-in pattern: MoveInstantXZY -> SetPathing(1) -> ... -> Walk)."""
    return encode(0xA8, active)


def setup_jump(x: int, z: int, y: int, steps: int = 6) -> bytes:   # 0xE2 (SETVY3) argsize [2,2,2,1]
    """SetupJump(x, z, y, steps): set the destination + duration for a following Jump. Same arg
    convention as MoveInstantXZY -- (worldX, -worldY, worldZ) -- so encode (x, -y, z). `steps` is the
    jump duration in frames (0 -> 8). `y` is the world HEIGHT (up = positive; a ladder top is y>0).
    Pair with Jump(); the engine interpolates a parabolic arc from the actor's current pos to here."""
    return encode(0xE2, x, -y, z, steps)


def jump() -> bytes:                                 # 0xDC (JUMP3) 0 args
    """Jump(): perform the jump set up by SetupJump -- synchronous (blocks `steps` frames) and moves
    the actor along a parabolic arc to the SetupJump destination (incl. the height y)."""
    return encode(0xDC)


def set_jump_animation(anim: int, a: int = 2, b: int = 6) -> bytes:   # 0x94 (SETJUMP) argsize [2,1,1]
    """SetJumpAnimation(anim, a, b): set the animation played during the next Jump arc (e.g. a ladder
    mount/dismount climb-grab). Verified vs field 706's vine: ``94 00 BF29 02 06`` = (10687, 2, 6)."""
    return encode(0x94, anim, a, b)


def run_jump_animation() -> bytes:                   # 0x9C (RUNJUMP) 0 args
    """RunJumpAnimation(): play the animation set by SetJumpAnimation (paired with a Jump)."""
    return encode(0x9C)


def run_land_animation() -> bytes:                   # 0x9D (RUNLAND) 0 args
    """RunLandAnimation(): play the landing animation after a Jump arc."""
    return encode(0x9D)


def set_animation_flags(a: int, b: int) -> bytes:    # 0x3F (ANIMFLAG) argsize [1,1]
    """SetAnimationFlags(a, b): configure the actor's animation blending. A ladder climb sets (1,0) at
    mount and restores (0,0) on dismount (field 706). Verified: ``3F 00 01 00`` = (1, 0)."""
    return encode(0x3F, a, b)


def set_animation_in_out(a: int, b: int) -> bytes:   # 0x3D (ANIMINOUT) argsize [1,1]
    """SetAnimationInOut(a, b): set the in/out frame window of the current animation. Verified vs
    field 706: ``3D 00 00 00`` = (0, 0)."""
    return encode(0x3D, a, b)


def add_character_attribute(flag: int) -> bytes:     # 0xCC (ADDATTR) argsize [2]
    """AddCharacterAttribute(flag): set a character attribute bit. Flag 4 = the LADDER flag -- tells
    the engine the actor is on a ladder so it isn't snapped to the floor during a height climb."""
    return encode(0xCC, flag)


def remove_character_attribute(flag: int) -> bytes:  # 0xCD (DELATTR) argsize [2]
    """RemoveCharacterAttribute(flag): clear a character attribute bit (e.g. 4 = ladder, on dismount)."""
    return encode(0xCD, flag)


def disable_move() -> bytes:                         # 0x2D (UCOFF) 0 args
    """DisableMove(): lock the player's movement control (cutscene start)."""
    return DISABLE_MOVE


def enable_move() -> bytes:                          # 0x2E (UCON) 0 args
    """EnableMove(): restore the player's movement control (cutscene end)."""
    return ENABLE_MOVE


# --- text windows ---
# Window ids run 0..7; 255 is the engine's "no window" SENTINEL and must never be emitted
# (studies/messages/SURVEY.md §1). Re-issuing a live id REPLACES that window (ETb.cs:96); distinct
# ids coexist. Depth is 68 - 2*id, so LOWER id draws in FRONT -- but see :func:`raise_windows`.
NO_WINDOW = 255


def window_sync(win: int, flags: int, text_id: int) -> bytes:   # 0x1F
    return encode(0x1F, win, flags, text_id)


def window_async(win: int, flags: int, text_id: int) -> bytes:  # 0x20
    return encode(0x20, win, flags, text_id)


def close_window(win: int) -> bytes:                            # 0x21 (CLOSE) argsize [1]
    """CloseWindow(win): dispose window ``win``. Two engine surprises, both playtest-relevant:

    * on a ``[PAGE]``-split entry this TURNS THE PAGE instead of closing (``Dialog.Hide()``
      short-circuits while pages remain -- Dialog.cs:616-624), so a paged window needs one close
      per remaining page;
    * it can BLOCK after all -- a window carrying a voice-acting clip and no choices stalls the
      script until the clip ends (DoEventCode.cs:527-558)."""
    return encode(0x21, win)


def wait_window(win: int) -> bytes:                             # 0x54 (WAITMES) argsize [1]
    """WaitWindow(win): block (``gCur.wait = 254``) until window ``win`` is no longer active --
    the second half of stock's most common message idiom, ``WindowAsync ; RaiseWindows ; WaitWindow``
    (7,285 of 7,590 RaiseWindows sit immediately after a WindowAsync). Waiting a window that was
    never opened returns immediately; waiting one the script never closes hangs forever."""
    return encode(0x54, win)


def raise_windows() -> bytes:                                   # 0x8E (RAISE) 0 args
    """RaiseWindows(): lift every ACTIVE window above the fade-filter panel (+22 depth,
    ``DialogManager.RiseAll``). Needed only inside a FadeFilter bracket -- the fader is a UI layer
    above dialog depth 54-68, and this is what puts text over it (THE RAISE LAW, SURVEY §11b);
    stock's multi-window UIs (the Treno keypad) never call it.

    ⚠ **THE RAISE-SATURATION LAW.** The raise is CLAMPED, not uniform: a window is bumped only
    while its depth is ``< DialogMaximumDepth + DialogAdditionalRaiseDepth`` (= 68 + 22 = 90,
    DialogManager.cs:436-446). Window 0 starts at 68 and saturates at 90 after ONE raise, while
    window 7 starts at 54 and climbs 76 -> 98 -- so once a scene issues a third raise the id order
    INVERTS and the higher id draws in front. Stock never trips this because it raises once per
    window OPEN (each new window enters below the raised ones and is lifted with them). Emit it the
    same way -- one raise per open, never a bare re-raise of an unchanged stack."""
    return encode(0x8E)


def set_dialog_progression(value: int) -> bytes:                # 0xE3 (SETSIGNAL) argsize [1]
    """SetDialogProgression(value): write ``ETb.gMesSignal`` (DoEventCode.cs:2980), which scripts
    read back as **sysvar 8**. This is the script half of FF9's text-synchronized handshake; the
    text half is the ``[SIGL=n]``/``[INCS]`` tags, which fire when their position in the string
    APPEARS on screen (DialogBoxSymbols.OnSignal, typewriter-aware and de-duplicated to one signal
    per EventEngine tick). Stock's use is always zero-then-wait: 694 sets across 81 fields, and in
    the Zorn & Thorn field EVERY set is 0 -- the counting is done entirely by in-text tags."""
    return encode(0xE3, value)


# --- audio ---
def run_sound_code(sound_code: int, sound_id: int) -> bytes:    # 0xC5  argsize [2,2]
    return encode(0xC5, sound_code, sound_id)


# --- visual ---
def fade_filter(a: int, b: int, c: int, d: int, e: int, f: int) -> bytes:  # 0xEC  6x1
    return encode(0xEC, a, b, c, d, e, f)


# --- the scripted camera (studies/photo-mode: rung 0 proved each of these in-game) ---
def move_camera(x, y, dur: int = 1, typ: int = 0) -> bytes:   # 0x6F [2,2,1,1]
    """MoveCamera(x, y, dur, type): scroll the view centre to canvas (x, y) over ``dur`` ticks, then HOLD there --
    follow stays off until a ReleaseCamera (FieldMap.cs:1461-1484, 1839-1900). ``x`` / ``y`` are ints or assembled
    expression bytes (arg-flag bits 0 / 1). The engine clamps X only at issue and only under widescreen, and never
    clamps Y: a caller clamps. A 0 duration is a NaN (type 0) or a per-tick DivideByZero (type 8) -- refused, as
    is any type but 0 (linear) and 8 (cosine)."""
    if not 1 <= int(dur) <= 255:
        raise ValueError(f"MoveCamera duration {dur} is outside 1..255 (0 divides by zero in the engine)")
    if int(typ) not in (0, 8):
        raise ValueError(f"MoveCamera type {typ} is neither 0 (linear) nor 8 (cosine)")
    flags = (1 if isinstance(x, (bytes, bytearray)) else 0) | (2 if isinstance(y, (bytes, bytearray)) else 0)
    return encode(0x6F, x, y, int(dur), int(typ), arg_flags=flags)


def release_camera(dur: int, typ: int = 0) -> bytes:           # 0x70 [1,1]
    """ReleaseCamera(dur, type): glide from the held view to the player's follow point -- computed ONCE, here --
    then follow resumes. Re-issued every tick it re-reads the point (the photo-mode tracking exit). 1..254 (255
    is read back as the engine's -1 = 30 only through an expression; a 0 divides by zero)."""
    if not 1 <= int(dur) <= 254:
        raise ValueError(f"ReleaseCamera duration {dur} is outside 1..254")
    if int(typ) not in (0, 8):
        raise ValueError(f"ReleaseCamera type {typ} is neither 0 (linear) nor 8 (cosine)")
    return encode(0x70, int(dur), int(typ))


def calculate_screen_origin() -> bytes:                          # 0xEA (no operands)
    """CalculateScreenOrigin: the view centre into B_SYSVAR[12] / [13], in MoveCamera's own space (FieldMap.cs:
    869-878). 0xA9 writes the same two registers -- copy them before anything else runs."""
    return encode(0xEA)


# --- battles ---
def set_random_battles(slot: int, b1: int, b2: int, b3: int, b4: int) -> bytes:  # 0x3C [1,2,2,2,2]
    return encode(0x3C, slot, b1, b2, b3, b4)


def set_random_battle_frequency(freq: int) -> bytes:   # 0x57 [1]
    return encode(0x57, freq)


# --- field camera (multi-camera) ---
def set_field_camera(cam_id: int) -> bytes:            # 0x7E (SETCAM) [1]
    """SetFieldCamera(cam_id): switch the active background camera (engine SetCurrentCameraIndex)."""
    return encode(0x7E, cam_id)


def enable_dialog_choices(avail_mask: int, default: int = 0) -> bytes:   # 0x7C (CHOOSEPARAM) [2,1]
    """EnableDialogChoices(avail_mask, default): configure the NEXT choice window. ``avail_mask`` is the
    availability bitmask (bit i = row i selectable, LSB-first; -1/0xFFFF = all on) -> ETb.sChooseMask;
    ``default`` is the initially-highlighted row. The engine only APPLIES the mask if the choice text
    carries a ``[PCHM]`` tag (``[PCHC]`` passes default/cancel but ignores the mask). Grounded in the
    field-100 ATE menu: ``EnableDialogChoices( VAR_GenInt16_241 | 32768, 0 )``. See content.choice."""
    return encode(0x7C, avail_mask & 0xFFFF, default)


def enable_dialog_choices_var(mask_expr: bytes, default: int = 0) -> bytes:   # 0x7C, arg0 = expression
    """EnableDialogChoices where the mask is a RUNTIME EXPRESSION (e.g. a scratch var built from story
    flags) rather than a literal. ``mask_expr`` is a bare RPN token blob terminated by ``0x7F`` (see
    ``region.var_expr``); the gArgFlag bit for arg0 is set so the engine evaluates it (getv->CalcExpr).
    Real-field verified (Dali/Storage 407: ``7c 01 d9 21 7d 04 00 26 7f 00`` = ``EnableDialogChoices(VAR | 4, 0)``)."""
    return encode(0x7C, mask_expr, default, arg_flags=0b01)


def terminate_entry(entry: int = 255) -> bytes:        # 0x1C (KILL) [1]
    """TerminateEntry(entry): stop an entry's code (255 = This). Used to deactivate a switch zone."""
    return encode(0x1C, entry)


# --- field transitions (a ladder top that exits to another field / the world map) ---
# NOTE: there is deliberately NO preload_field() helper. FF9's PreloadField is opcode 0xFD (HINT),
# "ignored in the non-PSX versions" -- a no-op on Steam, so a Field() alone warps. Do NOT encode it as
# 0x2A: that opcode is **Battle**, and emitting it before a Field warp literally starts a battle using
# the field id as the battle-scene id (invalid id -> InitBattleScene null-ref crash; valid id -> a real
# battle). This bit us once; keep the warp to just Field().
def field(target: int) -> bytes:                          # 0x2B (MAPJUMP) argsize [2]
    """Field(target): transition to field ``target`` (arriving via the entrance var D8:2, set just
    before). Verified vs field 70's warp: ``2B 00 <id>``."""
    return encode(0x2B, target)


def world_map(entry: int) -> bytes:                       # 0xB6 (WMAPJUMP) argsize [2]
    """WorldMap(entry): transition to the world map at ``entry`` -- a world-exit vine's top boundary
    (e.g. Gizamaluke's vine to the world map). Real fields branch the entry by story-progress; this
    emits the simple single-target form."""
    return encode(0xB6, entry)


# --- inventory (events / treasure) ---
def add_item(item_id: int, count: int = 1) -> bytes:   # 0x48 (ITEM) argsize [2, 1]
    """AddItem(item_id, count): add an item to the party inventory (real-chest opcode)."""
    return encode(0x48, item_id, count)


def remove_item(item_id: int, count: int = 1) -> bytes:   # 0x49 (ITEMDELETE) argsize [2, 1]
    """RemoveItem(item_id, count): take ``count`` of an item from the party inventory (the symmetric
    counterpart of :func:`add_item` -- a trade / quest-item consume). The engine removes up to what's
    held, so removing more than carried is a safe clamp, not an error."""
    return encode(0x49, item_id, count)


def set_text_variable(slot: int, value: int) -> bytes:   # 0x66 (MESVALUE) argsize [1, 2]
    """SetTextVariable(slot, value): set dialogue text-variable ``slot`` -> ``value`` (ETb.gMesValue).
    A ``[ITEM=slot]`` tag in the next window renders that value's item name, ``[VAR=slot]`` its number.
    The chest "Received [ITEM=0]!" pattern uses SetTextVariable(0, item) (real-field verified, field 407:
    ``66 00 00 ec 00`` = SetTextVariable(0, 236))."""
    return encode(0x66, slot, value)


# THE EXPRESSION-VALUED SETTEXTVARIABLE ceiling, restated where a caller can see it. A COMPUTED
# intermediate is 26-bit SIGNED, not Int32: every operator result lands on the CalcStack through
# EBin.expr_Push_v0_Int24 (EBin.cs:1270-1274), which ORs the Int26 class tag into bits 26-28 with NO
# mask on _v0, and is read back as ``(t0 << 6) >> 6`` (EBin.cs:1682-1684). Overflow therefore WRAPS
# SILENTLY mod 2^26: the OR forces the class bits to Int26 whatever the high bits held, and the read
# sign-extends bit 25 (measured in-game, studies/roll-stream rung 0: 2^25 - 1 + 1 reads back -2^25) --
# a wrong value, not an exception. (B_CONST4/B_SYSVAR mask explicitly at EBin.cs:1232/:1243.) Only a BARE TERMINAL var token bypasses the push and returns a full Int32 through getv().
# Same number the behavior tables already carry as TABLE_VALUE_MIN/MAX (content/behavior.py:750-751).
# Enforced on LITERALS at the call site: exprasm.assemble_token refuses a const4(N) outside this window.
EXPR_VALUE_MIN = -(1 << 25)
EXPR_VALUE_MAX = (1 << 25) - 1


def set_text_variable_expr(slot: int, expr: bytes) -> bytes:   # 0x66 (MESVALUE), arg1 = expression
    """SetTextVariable where the VALUE is a runtime EXPRESSION, not an immediate.

    ``expr`` is a bare RPN token blob terminated by ``0x7F`` (build it with
    :func:`~ff9mapkit.eb.exprasm.assemble`, e.g. ``assemble("Null.SBit[5] B_EXPR_END")``).

    Layout ``66 02 <slot:u8> <tokens... 7F>``. The ``02`` is the instruction's gArgFlag byte, read
    UNCONDITIONALLY right after the opcode (EventEngine.DoEventCode.cs:43,
    ``this.gArgFlag = this.geti()``), and **the flag bit index is the OPERAND index, consumed left to
    right**: MESVALUE reads arg0 via ``getv1`` and arg1 via ``getv2`` (DoEventCode.cs:520-527), and
    each tests ``gArgFlag & 1`` then shifts (EventEngine.cs:1331-1345 / :1347-1362). So bit0 -> slot,
    bit1 -> value; 0b10 leaves the slot an immediate and evaluates the value (CalcExpr -> getv).

    WHY IT MATTERS: the IMMEDIATE form's value operand is a sign-extended Int16 read
    (``(geti() | geti()<<8) << 16 >> 16``), i.e. capped at +/-32767. The expression form is the only
    way to publish a live counter past that -- but see :data:`EXPR_VALUE_MAX`: a COMPUTED value is
    26-bit signed, not Int32.

    NOT a new mechanism -- this names an encoding the kit already emits in-game-proven at
    ``content/behavior.py:2640-2643`` (the behavior HUD's live pass), ``content/numinput.py:413``
    (the Treno bid stepper's submit echo) and ``content/mognet.py:292`` (mail sender names). The
    naming/docstring precedent is :func:`enable_dialog_choices_var` (the same trick on 0x7C arg0)."""
    if not expr or expr[-1] != 0x7F:
        raise ValueError("set_text_variable_expr: expr must be a B_EXPR_END (0x7F)-terminated token "
                         "blob -- the engine's CalcExpr walks to that terminator, so an unterminated "
                         "blob runs off into the next instruction's bytes")
    return encode(0x66, slot, expr, arg_flags=0b10)


def add_gil(amount: int) -> bytes:                     # 0xCE (GILADD) argsize [3]
    """AddGil(amount): add gil to the party purse. ``amount`` is an UNSIGNED 24-bit value -- the engine
    does ``party.gil += amount`` (caps at 9999999), so a negative here wraps to a huge add. To SUBTRACT
    gil use :func:`remove_gil`."""
    return encode(0xCE, amount)


def remove_gil(amount: int) -> bytes:                  # 0xCF (GILDELETE) argsize [3]
    """RemoveGil(amount): subtract gil from the party purse (engine ``party.gil -= amount``, floored at
    0). ``amount`` is a POSITIVE 24-bit value."""
    return encode(0xCF, amount)
