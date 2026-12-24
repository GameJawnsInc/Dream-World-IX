"""Multi-actor cutscene CONDUCTOR -- FF9's central-director idiom (memory project-ff9-cutscene-multiactor).

A from-9-real-fields study (565/909/2554/2207/2169 ...) found FF9 coordinates 2+ scripted actors with a
single CONDUCTOR function -- NOT a per-actor flag handshake. ONE function (a code entry armed by
``InitCode`` in Main_Init) owns the control lock and sequences every actor, addressing each one BY UID via
the ``*Ex`` opcode family (``WindowSyncEx`` / ``TimedTurnEx`` / ``RunAnimationEx`` ...) so it never has to
context-switch into the actor. An actor's UID is its entry slot (``sid``); the player/control character is
uid 250 (the engine remaps 250 -> the active control uid). Timing between beats is a plain ``Wait``.

This module drives a flat, actor-tagged ``steps`` list. Beats run SEQUENTIALLY by default --
``say`` / ``turn`` / ``anim`` / ``walk`` driven on a named actor by id, plus ``wait`` / ``set_flag`` at the
conductor level -- but a beat marked ``with_prev = true`` runs IN PARALLEL with the beat(s) before it.

PARALLEL beats ("these run together") use FF9's real async-fork + script-level join, confirmed in the engine
(``EventEngine.DoEventCode.cs``: ``requestAcceptable(obj, lv) == lv < obj.level``):
  * each parallel member is FORKED non-blocking -- a walk via ``RunScriptAsync`` (op 0x10, which bypasses the
    level gate and spawns the walk in the actor's context), an anim via ``RunAnimationEx``, a turn via
    ``TimedTurnEx`` (fire-and-forget; its hold folds into the join Wait);
  * the conductor then JOINS: one ``Wait`` covering the longest anim hold (anims play while walks run async),
    then a ``RunScriptSync`` (op 0x14) into each walking actor's bare-``RETURN`` join tag -- which ``stay()``s
    on the actor's busy script level until its async walk RETURNs (frees the level). That per-actor sync-drain
    is the engine's ONLY async barrier (``WaitSharedScript`` only joins the SAME object's own shared script,
    not a global wait). A ``say`` / ``wait`` / ``set_flag`` is a sequential barrier -- never ``with_prev``.

Softlock care, mirroring the kit's existing cutscene rules:
  * ``turn`` uses ``TimedTurnEx`` (animated, the stock look) + a fixed ``Wait`` hold -- never
    ``WaitTurnEx`` (a clip that doesn't drive the wait to completion hangs it);
  * ``anim`` uses ``RunAnimationEx`` + a fixed ``Wait`` hold -- never ``WaitAnimationEx`` (same hang risk).
"""

from __future__ import annotations

import struct

from ..eb import EbScript, cmdasm, edit, opcodes
from . import object as _object        # seat_entry (verbatim below-party-band seating)
from . import region as _region
from . import event as _event
from . import cutscene as _cutscene   # shared: once_flag_for / DEFAULT_WARMUP / ANIM_HOLD / REORDER_WAIT / say

PLAYER_UID = _cutscene.PLAYER_UID      # 250 -> the engine's control-character sentinel

# Spin-wait (frames) for the field/engine to grant control before locking. A field's entry transition
# (fade + scrolling-camera settle) RE-ENABLES control at a frame a fixed warmup can't predict -- in-game
# (2026-06-28) the player could walk + dismiss the first dialogue while the camera settled, then lost
# control. So: DisableMove, then SPIN until the engine RE-grants control, then DisableMove again -- the
# re-lock lands AFTER the grant and holds. Capped so a field that never re-grants can't hang.
CONTROL_POLL_CAP = 240                 # frames (~8s). Was 90 (~3s) -- IN-GAME DISPROVEN 2026-07-12 on the
#                                        stolen-ember campaign: a BG-borrow/scrolling (Moguri'd) field's
#                                        entry grant can land AFTER 3s, so the spin fell through, the beats
#                                        started, and the LATE grant handed the player control mid-scene
#                                        (walking into the actor's path stalls its synchronous walk forever).
#                                        The cap is now pacing-only: the WATCHDOG below owns correctness.

# The control WATCHDOG (the deterministic half of the fix): a tiny concurrent code entry that, while a
# scene-running MAP flag is up, re-locks control within ONE frame of ANY grant -- whatever granted it (the
# field's own Main_Init EnableMove, the engine's entry transition, a hotfix). The conductor raises the flag
# on entry and lowers it before restoring control; the spin above then only PACES the scene start.
WATCHDOG_MAP_FLAG = 110                # MAP bit (transient): clear of the dispatch once-band (80+k),
#                                        the camera Map-byte 24, and the field-init bits 144-159


# TALK-STARTED SCENES (`[[cutscene]] trigger = { npc = "<name>" }`). A cast scene that waits for the player to talk
# to an NPC instead of playing on entry. Two transient MAP bits per such scene, a handshake between the conductor
# and the NPC's talk function (tag 3):
#   * WAITING -- the conductor raises it once it has passed its story gates and once-flag at load, and lowers it
#     when it starts. The talk arms the scene ONLY while it is up, so a talk can never lock the player with no scene
#     left to run (a played once-scene, a closed gate, or a scene still to come all leave it down, and the NPC says
#     its own line).
#   * GO -- the talk raises it, after DisableMove (the talk function's own lock, so not one free frame separates the
#     press from the scene); the conductor's wait loop sees it on its next tick.
# The conductor then locks WITHOUT the entry grant-spin: the spin waits for the field-entry grant, which has long
# since landed by the time anyone can talk, so it would only run to its cap (8 s of dead air). The watchdog still
# rises first, as for an entry scene. Bits 112-127 (Map bytes 14-15): clear of the entry once-band (80+k, below the
# watchdog's 110), the field-init bits 144-159 and every fixed MAP bit the kit uses -- 8 talk scenes per field.
TALK_BIT_BASE = 112
MAX_TALK_SCENES = 8


def talk_scene_bits(j: int) -> tuple:
    """``(waiting_bit, go_bit)`` for the ``j``-th talk-started scene of a field (author order)."""
    if not 0 <= int(j) < MAX_TALK_SCENES:
        raise ValueError(f"a field holds at most {MAX_TALK_SCENES} talk-started scenes (got index {j})")
    return TALK_BIT_BASE + 2 * int(j), TALK_BIT_BASE + 2 * int(j) + 1


def talk_preempt(waiting_bit: int, go_bit: int, *, lock_menu: bool = False) -> bytes:
    """The head of a talk function whose NPC starts a scene: ``if (Map.Bit[waiting]) { DisableMove [DisableMenu];
    Map.Bit[go] = 1; RETURN }`` -- falls through to the NPC's own talk body when no scene is waiting."""
    body = opcodes.DISABLE_MOVE + (opcodes.DISABLE_MENU if lock_menu else b"")
    body += _region.set_var(_region.MAP_BOOL, int(go_bit), 1) + opcodes.RETURN
    return _region.if_block(_region.cond_truthy(_region.MAP_BOOL, int(waiting_bit)), body)


def zone_trigger_body(waiting_bit: int, go_bit: int, *, press: bool = False, lock_menu: bool = False) -> bytes:
    """The body of a ZONE-started scene's region: the talk preempt's arm, as a region function. A WALK zone is the
    tread func (tag 2, run every frame the player stands in it while he has control), so it leads with the tread
    movement gate like every kit tread region; the arm then locks on the first frame and the zone goes quiet (no
    control, and WAITING drops when the scene starts). A PRESS zone is the action func (tag 3, fired by the button)
    and needs no gate -- the press proves control (the [[event]] action shape). The ops after DisableMove run in the
    same tick, as the ladder/jump tread dispatch's own DisableMove + RunScriptSync do."""
    arm = talk_preempt(waiting_bit, go_bit, lock_menu=lock_menu)
    return (b"" if press else _region.MOVEMENT_GATE) + arm + opcodes.RETURN


def inject_zone_trigger(data, zone, bits, *, press: bool = False, bubble: bool = False,
                        lock_menu: bool = False) -> bytes:
    """Seat and arm the region of a ZONE-started scene (``trigger = { zone = [...], on = "walk" | "press" }``).
    ``bubble`` (press only) shows the "!" while the player stands in the zone -- but only while the scene waits
    (the gate RETURNs before arming it otherwise, the retired-lever shape), so a played scene's zone shows nothing."""
    waiting, go = bits
    gate = _region.if_block(_region.cond_not(_region.MAP_BOOL, int(waiting)), opcodes.RETURN)
    out, _slot = _region.inject_region(data, [tuple(p) for p in zone],
                                       zone_trigger_body(waiting, go, press=press, lock_menu=lock_menu),
                                       tag=(_region.INTERACT_TAG if press else _region.RANGE_TAG),
                                       bubble=bool(press and bubble), bubble_gate=(gate if press and bubble else b""))
    return out


def wait_for_talk(waiting_bit: int, go_bit: int) -> bytes:
    """The conductor's wait for its talk: raise WAITING, spin a frame at a time until GO, then lower both."""
    return (_region.set_var(_region.MAP_BOOL, int(waiting_bit), 1)
            + _region.while_block(_region.cond_not(_region.MAP_BOOL, int(go_bit)), opcodes.wait(1))
            + _region.set_var(_region.MAP_BOOL, int(waiting_bit), 0)
            + _region.set_var(_region.MAP_BOOL, int(go_bit), 0))


def watchdog_body(flag: int = WATCHDOG_MAP_FLAG) -> bytes:
    """The watchdog entry's function body: an infinite 1-frame poll -- while MAP ``flag`` is up (a cast
    scene owns control) and the engine has (re)granted ``usercontrol``, ``DisableMove`` re-locks it. Armed
    once per field from Main_Init; idles at one expression per frame when no scene is running."""
    lines = [
        "top:",
        f"SET({{Map.Bit[{int(flag)}] B_SYSVAR[2] B_ANDAND B_EXPR_END}})",  # scene running AND control granted
        "JMP_IFNOT(rest)",
        "DisableMove()",                                   # a late/rogue grant -> re-lock within one frame
        "rest:",
        "op_22(1)",
        "JMP(top)",
    ]
    return cmdasm.assemble_block("\n".join(lines))


def inject_watchdog(data, *, flag: int = WATCHDOG_MAP_FLAG, reserve_party_band: bool = False) -> bytes:
    """Append + arm the control watchdog as its own code entry (once per field -- shared by every cast
    scene via the one MAP flag).

    ⚠ THE TICK-ORDER LAW (in-game 2026-07-12, the 8-second scene-start stall): tick order = Main_Init
    activation order, and the conductor's grant-catch spin must CHECK before the watchdog's re-lock each
    frame, while the watchdog must tick AFTER the grant sources (the player entry's EnableMove) -- else
    the watchdog kills every grant in the frame it lands and the spin starves to its full
    CONTROL_POLL_CAP (~8s of dead air before every scene). So the watchdog and its conductors PIN to the
    Main_Init INSERT path (never a Wait filler -- filler positions vary with the field's content mix; the
    gate-law fix freed two late fillers and this InitCode landed AFTER the player, starving both stolen-
    ember scenes). Insert is LIFO at Main_Init start: activate the watchdog FIRST, conductors after ->
    conductors sit above it and tick first."""
    entry = bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + watchdog_body(flag) + opcodes.RETURN
    out, slot = _object.seat_entry(data, entry, reserve_party_band=reserve_party_band)
    return edit.activate_block(out, opcodes.init_code(slot, 0))


def wait_for_control_then_lock(cap: int = CONTROL_POLL_CAP) -> bytes:
    """Bytecode that spins until ``IsMovementEnabled`` (sysvar 2) becomes true -- the field/engine's entry
    control-grant -- then ``DisableMove`` so the lock lands AFTER that grant. Used AFTER an initial
    DisableMove, so it waits for the engine to RE-enable control (its entry-transition grant) and re-locks.

    Unrolled (no loop counter -> no MAP-byte out-of-bounds risk): ``cap`` copies of
    ``push IsMovementEnabled; JMP_IF granted; Wait(1)`` then ``granted: DisableMove``. Each check exits early
    via a forward ``JMP_IF`` the moment control is granted; if it's never granted the block falls through
    after ``cap`` frames and locks anyway. Assembled with :func:`cmdasm.assemble_block` (resolves the jumps)."""
    lines = []
    for _ in range(int(cap)):
        lines.append("SET({B_SYSVAR[2] B_EXPR_END})")   # push IsMovementEnabled (engine usercontrol)
        lines.append("JMP_IF(granted)")                  # granted -> stop spinning
        lines.append("op_22(1)")                         # else wait one frame and re-check
    lines += ["granted:", "DisableMove()"]               # lock NOW (after the grant) -- the lock that sticks
    return cmdasm.assemble_block("\n".join(lines))


def _uid_for(name, uid_by_name):
    """Resolve an actor NAME to its runtime UID: ``"player"`` -> 250 (control char); else its entry slot."""
    if name == "player":
        return PLAYER_UID
    return uid_by_name.get(name)


def actor_say(uid: int, text_id: int, *, flags: int = 128, window: int = 0) -> bytes:
    """Step: the actor at ``uid`` speaks ``text_id`` -- ``WindowSyncEx(uid, window, flags, txid)`` (the
    window is attributed to that actor by id, so its tail points at them). Blocks until dismissed."""
    return opcodes.window_sync_ex(uid, int(window), flags, int(text_id))


def actor_turn(uid: int, angle: int, hold: int = _cutscene.TURN_HOLD) -> bytes:
    """Step: face ``angle`` (0=S, 64=W, 128=N, 192=E) ANIMATED -- ``TimedTurnEx(uid, angle, 16)`` + a
    fixed ``Wait`` hold (the anim-hold idiom; NOT ``WaitTurnEx``, which hangs if the turn anim doesn't
    drive it to completion)."""
    return opcodes.timed_turn_ex(uid, int(angle), _cutscene.TURN_SPEED) + opcodes.wait(int(hold))


def actor_anim(uid: int, anim: int, hold: int = _cutscene.ANIM_HOLD) -> bytes:
    """Step: play ``anim`` on the actor then hold ``hold`` frames -- ``RunAnimationEx(uid, anim)`` + a fixed
    ``Wait`` (NOT ``WaitAnimationEx``, which hangs if the clip doesn't drive the wait to completion)."""
    return opcodes.run_animation_ex(uid, int(anim)) + opcodes.wait(int(hold))


WALK_LEVEL = 2          # RunScript script-level for a walk call (matches real fields 565/909/2554)
WALK_TAG_BASE = 20      # first walk-choreography tag added to an actor's entry (clear of inject_npc's 0/1/3)
PARALLEL_JOIN_TAG = 19  # a bare-RETURN tag added to a PARALLEL-walking actor's entry; the conductor
                        # RunScriptSyncs into it to block until the actor's async walk frees its script
                        # level (the join). Distinct from the walk tags (20+) and inject_npc's 0/1/3.


def join_tag_body() -> bytes:
    """The body of a parallel-walk JOIN tag: a bare ``RETURN``. The conductor ``RunScriptSync``s into it
    AFTER forking an async walk on the same actor -- the sync ``stay()``s on the actor's busy script level
    until the walk RETURNs (frees the level), then runs this (instant) and unblocks. Never polled (it's only
    ever called explicitly), so a 1-byte body is safe (unlike a tag-3 talk func)."""
    return opcodes.RETURN


def group_parallel(steps):
    """Group steps into PARALLEL runs: a step with ``with_prev = true`` joins the PRECEDING group; any other
    step starts a new group. Returns a list of groups, each a list of ``(index, step)``. (A ``with_prev`` on
    step 0 has no preceding group, so it becomes its own leader -- :func:`ff9mapkit.build._validate_conductor`
    flags that as an error; here we stay permissive.)"""
    groups = []
    for i, s in enumerate(steps):
        if s.get("with_prev") and groups:
            groups[-1].append((i, s))
        else:
            groups.append([(i, s)])
    return groups


# the step kinds that run as a pre-generated TAG on the actor's own entry (RunScriptSync'd into it, so the
# op executes in the actor's context -- base Walk/MoveInstant/TurnTowardObject act on the EXECUTING object,
# and SetObjectFlags (hide / show) writes the EXECUTING entry's own object only: `this.gCur.flags`).
TAG_STEP_KINDS = ("walk", "path", "teleport", "face_player", "hide", "show", "stand", "draw", "sheathe")
#: draw / sheathe: show or hide what the actor HOLDS (``[[npc]] holds``). The tag is the held prop's own (its
#: flags are its own to write); stock's held sword is shown with flags 7 (Sword_Init, field 554's Steiner).
HELD_STEP_KINDS = ("draw", "sheathe")
VISIBILITY_STEP_KINDS = ("hide", "show")

# hide / show -- SetObjectFlags (0x93) writes flags = (flags & ~63) | (arg & 63) on the executing object
# (EventEngine.DoEventCode CFLAG). Bits: 1 drawn, 2 exempt-vs-player, 4 exempt-vs-NPC, 8 talk off (content/prop.py
# has the decode: 2 and 4 are collision EXEMPTIONS). HIDE = 14 is stock's despawn idiom, the most common argument in
# the 817 field scripts (x4455; also the engine's own chest hotfix INERT value): not drawn, walked through by both,
# no talk prompt -- hiding only bit 1 would leave an invisible wall and a talkable ghost (collision and talk never
# read the drawn bit: WalkMesh.Collision, ProcessEvents). SHOW = 5 is what every kit actor carries at runtime: the
# kit's NPC and player inits emit no SetObjectFlags, so the object keeps the engine's own Actor default -- the Actor
# constructor's `flags |= 4` (Actor.cs:17: exempt-vs-NPC) plus SetModel's `flags |= 1` (drawn) -- and 5 is also stock's
# own "show an actor" argument (x1912 in the 817 scripts). MEASURED in the game (check_hide.py, bench 31735): a kit NPC
# read flags 5 before any hide (an offline guess of 1 was wrong -- it would have made a shown NPC solid to other NPCs).
# tests/test_cutscene_visibility.py fences that a built NPC/player field still writes no 0x93 of its own.
HIDDEN_FLAGS = 14
SHOWN_FLAGS = 5


def _emit_sequential_step(i, s, uid_by_name, txids, ti, say_flags, tag_calls):
    """Emit ONE step run sequentially (blocking). Returns ``(bytes, new_ti)``. Vocab: ``say`` / ``turn`` /
    ``animation`` / ``walk`` / ``path`` / ``teleport`` / ``face_player`` (need an ``actor = "<name>"``;
    ``say`` without one = a narration line) + ``wait`` / ``set_flag`` (conductor-level). The
    :data:`TAG_STEP_KINDS` run as a ``RunScriptSync(2, uid, tag)`` into a pre-generated tag on the actor's
    OWN entry -- the conductor can't move an actor inline (base ``Walk``/``MoveInstantXZY``/
    ``TurnTowardObject`` act on the EXECUTING object; there is no targeted *Ex form) -- so the caller passes
    ``tag_calls`` (``step_index -> (uid, tag)``); the sync runs the tag in the actor's context (so it
    animates) and BLOCKS until it returns."""
    name = s.get("actor")
    uid = _uid_for(name, uid_by_name) if name else None
    if "say" in s:
        # per-step style/window override (an explicit step style wins over the scene's say_flags);
        # an actor-attributed line defaults to window 0 (stock's cutscene slot), narration to 1
        from . import text as _text
        _sf = _text.resolve_style(s.get("style"), default=say_flags)
        if s.get("dim"):
            # the letter bracket owns the whole presentation (async + RaiseWindows + WaitWindow;
            # the raise puts the text ABOVE the fade) -- actor attribution rides WindowAsyncEx
            from . import event as _event
            b = _event.message(txids[ti], window=int(s.get("window", 0 if uid is not None else 1)),
                               flags=_sf, actor_uid=uid, dim=s.get("dim", False),
                               dim_tint=s.get("dim_tint"))
        elif uid is not None:
            b = actor_say(uid, txids[ti], flags=_sf, window=int(s.get("window", 0)))
        else:
            b = _cutscene.say(txids[ti], window=int(s.get("window", 1)), flags=_sf)
        return b, ti + 1
    if "open" in s:
        # the ASYNC twin of `say`: the window stays up and the conductor runs on, so several actors
        # can hold windows at once (the unison shape). Attribution rides WindowAsyncEx when the step
        # names an actor.
        from . import text as _text
        return _cutscene.open_window(txids[ti],
                                     window=int(s.get("window", 0 if uid is not None else 1)),
                                     flags=_text.resolve_style(s.get("style"), default=say_flags),
                                     actor_uid=uid), ti + 1
    if "close" in s:
        return _cutscene.close_window(int(s["close"])), ti
    if "wait_window" in s:
        return _cutscene.wait_window(int(s["wait_window"])), ti
    if "raise" in s:
        return _cutscene.raise_windows(), ti
    if "set_signal" in s:
        return _cutscene.signal(int(s["set_signal"])), ti
    if "wait_signal" in s:
        return _cutscene.wait_signal(int(s["wait_signal"]),
                                     timeout=int(s.get("timeout", _cutscene.SIGNAL_GUARD_FRAMES))), ti
    if "wait" in s:
        return opcodes.wait(int(s["wait"])), ti
    if any(k in s for k in _cutscene.EFFECT_STEP_KINDS):
        return _cutscene.effect_step(s), ti
    if "set_flag" in s:
        sf = s["set_flag"]
        return _cutscene.set_flag(int(sf[0]), int(sf[1]) if len(sf) > 1 else 1), ti
    if "turn" in s:
        if uid is None:
            raise ValueError(f"conductor step {s!r}: turn needs actor = \"<name>\"")
        return actor_turn(uid, s["turn"]), ti
    if "animation" in s:
        if uid is None:
            raise ValueError(f"conductor step {s!r}: animation needs actor = \"<name>\"")
        return actor_anim(uid, s["animation"]), ti
    for kind in TAG_STEP_KINDS:
        if kind in s:
            if i not in tag_calls:
                raise ValueError(f"conductor step {s!r}: {kind} needs a pre-generated actor tag (tag_calls)")
            t_uid, t_tag = tag_calls[i]
            hold = opcodes.wait(_cutscene.ANIM_HOLD) if kind == "stand" and s.get("via") is not None else b""
            return opcodes.run_script_sync(WALK_LEVEL, t_uid, t_tag) + hold, ti   # run the actor's tag, block
    raise ValueError(f"unknown conductor step: {s!r}")


def _emit_parallel_group(group, uid_by_name, tag_calls, join_tags) -> bytes:
    """Emit a PARALLEL group (2+ beats that run together). Each member is FORKED non-blocking, then the
    conductor JOINS. Fork: a walk/path -> ``RunScriptAsync(2, uid, tag)`` (op 0x10, no level gate -> always
    spawns the tag in the actor's context); an animation -> ``RunAnimationEx`` (fire only, the hold is
    absorbed into the join); a turn -> ``TimedTurnEx`` (fire only, same). Join (block until the whole group
    is done): one ``Wait(max anim-hold)`` -- the anims play out while the walks run async alongside -- then a
    ``RunScriptSync(2, uid, join_tag)`` per WALKING actor, which ``stay()``s on the actor's busy script level
    until its async walk RETURNs (the engine's only async barrier). Only ``walk`` / ``path`` / ``turn`` /
    ``animation`` may be parallel members (``say`` / ``wait`` / ``set_flag`` / ``teleport`` / ``face_player``
    are sequential -- enforced by validation)."""
    fan, drains, max_hold, chain = [], [], 0, []
    for i, s in group:
        name = s.get("actor")
        uid = _uid_for(name, uid_by_name) if name else None
        if "walk" in s or "path" in s:
            if i not in tag_calls:
                raise ValueError(f"conductor parallel step {s!r}: walk/path needs a pre-generated tag")
            w_uid, w_tag = tag_calls[i]
            fan.append(opcodes.run_script_async(WALK_LEVEL, w_uid, w_tag))   # non-blocking fork (no level gate)
            jt = join_tags.get(w_uid)
            if jt is None:
                raise ValueError(f"conductor parallel step {s!r}: walk/path needs a join tag (join_tags)")
            if w_uid not in {u for u, _ in drains}:
                drains.append((w_uid, jt))
        elif "turn" in s:
            if uid is None:
                raise ValueError(f"conductor parallel step {s!r}: turn needs actor = \"<name>\"")
            fan.append(opcodes.timed_turn_ex(uid, int(s["turn"]), _cutscene.TURN_SPEED))  # fire only;
            max_hold = max(max_hold, _cutscene.TURN_HOLD)                   # hold -> the join Wait
        elif "camera" in s and s.get("_cam_chain"):    # a following camera: one timed linear pan per leg of
            chain = s["_cam_chain"]                        # the walk beside it, emitted after every fork
        elif "camera" in s:                            # the pan fires; its frames are the join Wait
            fan.append(_cutscene.camera_op(s))
            max_hold = max(max_hold, int(s.get("frames", _cutscene.CAMERA_DEFAULT_FRAMES)))
        elif "animation" in s:
            if uid is None:
                raise ValueError(f"conductor parallel step {s!r}: animation needs actor = \"<name>\"")
            fan.append(opcodes.run_animation_ex(uid, int(s["animation"])))  # fire only; hold -> the join Wait
            max_hold = max(max_hold, _cutscene.ANIM_HOLD)
        else:
            raise ValueError(f"conductor parallel step {s!r}: only walk/path/turn/animation/camera may run with_prev")
    out = b"".join(fan)
    for cx, cy, n in chain:
        out += opcodes.move_camera(cx, cy, n, 0) + opcodes.wait(n)
    max_hold = max(0, max_hold - sum(n for _, _, n in chain))
    if max_hold:
        out += opcodes.wait(max_hold)                  # anims play during this; walks run async alongside
    for w_uid, jt in drains:
        out += opcodes.run_script_sync(WALK_LEVEL, w_uid, jt)   # block until this actor's async walk frees its level
    return out


def compile_steps(steps, uid_by_name, txids, *, say_flags: int = 128, relock: bool = False,
                  tag_calls=None, join_tags=None) -> bytes:
    """Compile actor-tagged conductor steps to bytes. Beats run sequentially unless ``with_prev = true`` runs
    one IN PARALLEL with the preceding beat(s) -- see :func:`group_parallel`. A singleton group compiles via
    :func:`_emit_sequential_step` (a tag-kind -> blocking ``RunScriptSync``); a multi-member group via
    :func:`_emit_parallel_group` (async fork + sync-drain join). ``say`` steps consume ``txids`` in order;
    the actor name resolves to a UID via ``uid_by_name`` (or ``"player"`` -> 250). ``tag_calls``
    (``step_index -> (uid, tag)``) is required iff any step is a :data:`TAG_STEP_KINDS`; ``join_tags``
    (``uid -> join_tag``) iff any walk/path runs ``with_prev``.

    ``relock`` prefixes every GROUP with ``DisableMove`` -- see :func:`build_body` for why the entry control
    grant needs the spin-lock + per-group re-lock."""
    tag_calls = tag_calls or {}
    join_tags = join_tags or {}
    out, ti = [], 0
    for group in group_parallel(steps):
        if relock:
            out.append(opcodes.DISABLE_MOVE)          # re-lock: undo any entry-transition control re-grant
        if len(group) == 1:
            i, s = group[0]
            chunk, ti = _emit_sequential_step(i, s, uid_by_name, txids, ti, say_flags, tag_calls)
            out.append(chunk)
        else:
            out.append(_emit_parallel_group(group, uid_by_name, tag_calls, join_tags))
    if _cutscene.camera_holds(steps):              # a pan left held: home before the scene unlocks
        out.append(_cutscene.camera_home())
    return b"".join(out)


def walk_tag_body(x: int, z: int, speed: int | None = None) -> bytes:
    """The body of a per-actor WALK tag, run via RunScript in the actor's own context (gExec == the actor,
    so base ``Walk`` moves IT and animates). Reuses the kit's actor-walk recipe (SetWalkTurnSpeed(255) +
    StopAnimation + InitWalk + Walk -- no WaitTurn/WaitAnimation, which hang on a player clone) + a RETURN
    so the blocking ``RunScriptSync`` caller unblocks on arrival.

    A base ``Walk`` SELF-BLOCKS until arrival, so if another actor's collision box sits in the path it never
    arrives => softlock (in-game 2026-06-28: a walk into a neighbor locked). The cure is faithful STAGING --
    author clear paths between an actor's start and its target (real FF9 does the same; the kit can't reroute
    around live actors). A ``SetPathing(0)`` collision-off wrap was tried and dropped: off the walkmesh the
    Walk can fail to register arrival (a different hang) and the actor can drift off-mesh -- clean spacing is
    both safer and how the real game stages cutscene walks."""
    return _cutscene.actor_walk(int(x), int(z), speed) + opcodes.RETURN


def follow_tag_body(target_uid: int, speed: int | None = None) -> bytes:
    """A walk-up-to-a-LIVE-object tag body: ``WalkTowardObject`` (0x24 MOVA) walks toward the target's
    LIVE position each frame and -- the load-bearing engine fact (``MoveToward_mixed``'s follow mode) --
    **ends the moment it collides with that target**. So a ``walk = "@player"`` compiled this way cannot
    be blocked by the player standing in the path (in-game 2026-07-12: a build-time static target let a
    one-frame input window brick the scene -- the player stepped toward the actor and the frozen target
    landed inside the player's own box, stalling the synchronous Walk forever). This is FF9's own
    "NPC walks up to you" primitive; a third character in the path can still block (stage clear paths)."""
    body = b""
    if speed is not None:
        body += opcodes.encode(0x26, int(speed))           # SetWalkSpeed
    body += opcodes.encode(0x55, 255)                      # SetWalkTurnSpeed (the kit's actor-walk recipe)
    body += opcodes.encode(0x25)                           # InitWalk -- make the follow synchronous
    body += opcodes.encode(0x24, int(target_uid))          # WalkTowardObject(target) -- ends ON CONTACT
    return body + opcodes.RETURN


#: SetObjectFlags(7) -- drawn, exempt from collision with the player AND with NPCs: what a stock party member
#: carries while it walks INTO the leader (x3345 in the 817 field scripts, the second most common argument; e.g.
#: ``SetObjectFlags( 7 )`` ... ``Walk( x, z )`` ``SetObjectFlags( 14 )``). WalkMesh.Collision skips a pair only
#: when the walker carries the exemption bit for the other's kind AND the other carries the bit for the walker's:
#: a kit player and a kit NPC both carry 5 (bit 4), so the walker's own bit 2 is the one missing piece.
THROUGH_FLAGS = 7


def walk_into_tag_body(target_uid: int, speed: int | None = None) -> bytes:
    """A walk INTO a live object that ends in the walker vanishing (``walk = "@player", into = true``): stock's
    way of folding a party member back into the leader, whole and in ONE function as stock writes it
    (``SetObjectFlags( 7 )`` ... ``Walk( x, z )`` ``SetObjectFlags( 14 )``): flags 7, the engine follow of
    :func:`follow_tag_body`, then flags 14 the frame the walk ends. The hide is in the walker's own tag, not a
    later step, so it cannot wait on anything else the scene is doing (a separate ``hide`` after a parallel
    group left Steiner standing inside Freya for a second or two: owner, in the game).

    Why the follow and not a static ``Walk``: the target's LIVE position is where it must end (a leader moved
    by the scene is no longer at the spawn the build knows). Under flags 7 the follow never collides with its
    target, so it does not end on contact; it ends on ARRIVAL, the walk's other end condition
    (``MoveToward_mixed_ex``: squared distance to the target under speed squared, then it snaps onto the
    spot). Pathing stays ON: stock often pairs the flags with ``SetPathing(0)``, which the kit tried and
    dropped (see :func:`walk_tag_body`). The walker stays hidden until a ``show`` step or a room load."""
    follow = follow_tag_body(target_uid, speed)
    assert follow.endswith(opcodes.RETURN)
    return (opcodes.encode(0x93, THROUGH_FLAGS) + follow[:-len(opcodes.RETURN)]
            + opcodes.encode(0x93, HIDDEN_FLAGS) + opcodes.RETURN)


def walk_out_tag_body(own_uid: int, lead_uid: int, x: int, z: int, speed: int | None = None) -> bytes:
    """A walk OUT of a live object (``walk = <point>, out_of = "player"``): the reverse of
    :func:`walk_into_tag_body`, and stock's way of having a party member step out of the leader in the middle of
    a room. In one function, as stock writes it: the actor is put on the leader's LIVE spot
    (``MoveInstantXZY( GetEntryPosX(250), GetEntryPosZ(250), GetEntryPosY(250) )``, 265 times before a
    ``SetObjectFlags( 7 )`` in the 817 field scripts; here ``MoveInstantEx`` with the same two reads, which
    grounds the actor on the floor itself), shown under flags 7 (drawn, passing through everyone), walked to the
    point, and given the ordinary flags 5 (solid, talkable) when it arrives. The actor should start out of view
    (``[[npc]] hidden = true``), or it stands at its own spot until this step."""
    from ..eb import exprasm
    lx = exprasm.assemble(f"obj(uid={int(lead_uid)}).f[0] B_EXPR_END")
    lz = exprasm.assemble(f"obj(uid={int(lead_uid)}).f[2] B_EXPR_END")
    return (opcodes.move_instant_ex(int(own_uid), lx, lz) + opcodes.set_pathing(1)
            + opcodes.encode(0x93, THROUGH_FLAGS) + _cutscene.actor_walk(int(x), int(z), speed)
            + opcodes.encode(0x93, SHOWN_FLAGS) + opcodes.RETURN)


def path_tag_body(legs, speed: int | None = None) -> bytes:
    """The body of a per-actor PATH tag: several straight walk legs in order (each self-blocks until
    arrival, exactly like :func:`walk_tag_body`) + a RETURN. Used for an authored ``path`` step AND for an
    auto-routed ``walk`` (the builder's A* detour compiles to a path -- same as the single-actor lane did)."""
    return b"".join(_cutscene.actor_walk(int(x), int(z), speed) for x, z in legs) + opcodes.RETURN


def teleport_tag_body(x: int, z: int) -> bytes:
    """The body of a per-actor TELEPORT tag: an instant ``MoveInstantXZY`` in the actor's own context
    (there is no targeted *Ex form) + a RETURN. Instant -- the sync caller unblocks immediately."""
    return _cutscene.actor_teleport(int(x), int(z)) + opcodes.RETURN


def face_player_tag_body(speed: int = 16) -> bytes:
    """The body of a per-actor FACE-PLAYER tag: ``TurnTowardObject(250)`` in the actor's own context (the
    250 sentinel resolves to the control character) + a RETURN."""
    return _cutscene.actor_face(PLAYER_UID, speed) + opcodes.RETURN


def stand_tag_body(anim: int, via: int | None = None) -> bytes:
    """A ``stand`` step's tag: ``SetStandAnimation(anim)`` (0x33) on the actor itself -- the clip it idles in from
    now on, so a pose HOLDS (kneeling, sitting) where an ``animation`` step plays once and falls back to the idle.
    ``via`` is the clip that takes it there, played first in the SAME function, so the actor never shows its old
    idle or the held pose early: stock's own two shapes, counted in the 817 field scripts for kneeling --
    down, ``RunAnimation(Hiza_1) WaitAnimation SetStandAnimation(Hiza_2)`` (285); up, ``SetStandAnimation(Idle)
    RunAnimation(Hiza_3) WaitAnimation`` (376). The engine's op only writes ``actor.idle`` (the clip a finished
    animation falls back to), so with both ops in one tick no ``WaitAnimation`` is needed between them (it hangs
    on a player clone); the conductor waits the usual animation hold after the tag. The pose lasts until another
    ``stand`` step (``stand = "idle"``) or the room loads again. Both ops write the EXECUTING object only."""
    run = opcodes.run_animation(int(via)) if via is not None else b""
    return run + opcodes.set_stand_animation(int(anim)) + opcodes.RETURN


def visibility_tag_body(show: bool) -> bytes:
    """The body of a per-actor HIDE / SHOW tag: ``SetObjectFlags(14)`` (not drawn, walked through, no talk --
    stock's despawn idiom) or ``SetObjectFlags(5)`` (drawn, solid to the player, talkable -- the engine's Actor
    default every kit actor carries, measured in the game) in
    the actor's own context, + a RETURN. Instant. The hidden state lasts until the actor's own script or a field
    load sets its flags again (a room reload re-inits every object visible)."""
    return opcodes.encode(0x93, SHOWN_FLAGS if show else HIDDEN_FLAGS) + opcodes.RETURN


def build_body(steps, uid_by_name, txids, once_flag: int | None, *, flag_class=_region.GLOB_BOOL,
               warmup: int = _cutscene.DEFAULT_WARMUP, owns_control: bool = True,
               then_warp: int | None = None, say_flags: int = 128, ate_mode: int | None = None,
               reorder: int = _cutscene.REORDER_WAIT, tag_calls=None, join_tags=None,
               gate: bytes = b"", end_writes: bytes = b"", watchdog_flag: int | None = None,
               lock_menu: bool = False, stay_locked: bool = False, talk_bits: tuple | None = None,
               then_entrance: int | None = None, then_if: bytes = b"") -> bytes:
    """The conductor function body, run from a standalone ``InitCode``-armed code entry.

    ``talk_bits`` (``(waiting, go)`` from :func:`talk_scene_bits`) makes it a TALK-STARTED scene: inside the
    once-guard it first waits for its NPC's talk (:func:`wait_for_talk`), then locks WITHOUT the entry grant-spin
    (the talk already locked; the entry grant landed long ago), and its ``then_warp`` fires only when the scene
    played -- an entry scene's warp sits outside the guard on purpose (the ATE return), but a talk scene's would
    warp the player out of the room on every load after it had played.

    Shape: ``[Wait(reorder)] [DisableMove] [Wait(warmup)] <beats> [EnableMove]`` gated
    ``if (!once_flag) { ...; once_flag = 1 }`` when ``once_flag`` is set. The leading ``reorder`` Wait lets
    Main_Init reach its own ``EnableMove`` first so the conductor's ``DisableMove`` is the last control-setter
    (the lock sticks); the ``warmup`` Wait (after the lock, so the player can't wander) lets the field's entry
    fade settle AND lets the actor objects finish spawning before the conductor addresses them by uid.

    ``then_warp`` (a field id) ends the scene with a fade-to-black ``Field(then_warp)`` instead of restoring
    control (the warp sits OUTSIDE the once-gate so it always fires); the fade avoids the destination loading
    in the clear. With ``then_warp`` set, no ``EnableMove`` is emitted (the destination restores control).
    ``then_entrance`` names the arrival there, as a door does; ``None`` leaves the one the last door wrote.
    ``then_if`` as in :func:`ff9mapkit.content.cutscene.build_body`.

    Control lock (the load-bearing part -- two in-game iterations to get right, 2026-06-28): a fixed warmup
    can't beat the field's entry control-grant, which re-enables control as the fade + scrolling-camera settle
    finish (the player could walk + dismiss the first window mid-settle). So under ``owns_control`` the conductor
    (1) ``DisableMove`` immediately, (2) ``wait_for_control_then_lock`` -- SPINS until the engine RE-grants
    control, then ``DisableMove`` again so the lock lands AFTER the grant -- and (3) ``compile_steps(relock=True)``
    re-locks before every beat as a backstop. The spin doubles as the actor-spawn settle (it runs ~until the
    grant, by which point the InitObject'd actors exist for the by-id ``*Ex`` ops).

    A WALK-bearing locked scene (any ``walk``/``path`` step) also brackets the walkmesh attribute mask,
    stock's own macro pair: ``SetTriangleFlagMask(127)`` under the lock (RESTRICTED triangles become
    crossable, so a scripted route over a cutscene-only bridge/stair -- common on forked real fields --
    doesn't wedge), ``SetTriangleFlagMask(255)`` restored with the enable. A walkless scene emits neither
    (byte-identical to before); a ``then_warp`` scene skips the restore (the next field starts from a fresh
    mask -- 0, FieldMap.cs:432 -- and sets its own; WalkMesh.cs:1690's 255 is the legacy path's private mask)."""
    walks = any(("walk" in s or "path" in s) for s in steps)
    talk = talk_bits is not None
    if talk:                                          # a talk scene: no entry reorder -- it waits for its talk
        inner = wait_for_talk(*talk_bits)
    else:
        inner = opcodes.wait(int(reorder)) if reorder and reorder > 0 else b""
    if owns_control:
        if watchdog_flag is not None:                 # raise the scene-running flag FIRST: from here on the
            inner += _region.set_var(_region.MAP_BOOL, int(watchdog_flag), 1)   # watchdog re-locks ANY grant
        inner += opcodes.DISABLE_MOVE                 # disable, so the spin waits for the engine's RE-grant
        if lock_menu:                                 # the stock macro's menu pair: held for the whole scene
            inner += opcodes.DISABLE_MENU             # (the spin/per-beat re-locks only re-issue DisableMove;
        if not talk:                                  # a talk scene skips the spin: no entry grant is coming
            inner += wait_for_control_then_lock()     # ... spin to that grant, then re-lock (the lock that holds)
        if walks:
            inner += opcodes.set_triangle_flag_mask(127)   # restricted triangles crossable for the scene's walks
    elif warmup > 0:
        inner += opcodes.wait(int(warmup))            # no lock: still settle so the actors exist before the beats
    if ate_mode is not None:
        inner += opcodes.ate(int(ate_mode))           # compulsory-ATE HUD bracket (parity with narration)
    inner += compile_steps(steps, uid_by_name, txids, say_flags=say_flags, relock=owns_control,
                           tag_calls=tag_calls, join_tags=join_tags)
    if ate_mode is not None:
        inner += opcodes.ate(0)                       # disarm before control returns (close the bracket)
    if owns_control and watchdog_flag is not None:    # lower the flag BEFORE re-granting (on the warp path the
        inner += _region.set_var(_region.MAP_BOOL, int(watchdog_flag), 0)   # MAP array resets at field unload)
    restore = b""
    if owns_control:
        if stay_locked:
            # the ONE-WAY latch (stock's 156): end still locked + latch so nothing re-grants (the
            # Main_Reinit grant gate tests the same bit). Stock's enable macro skips the STFM restore
            # inside its 156 guard too, so a walk scene leaves the mask -- matched here.
            restore = _region.set_var(_region.MAP_BOOL, _region.STAY_LOCKED_IDX, 1)
        else:
            if lock_menu:
                restore += opcodes.ENABLE_MENU        # the menu mask is independent of the move lock --
            restore += opcodes.ENABLE_MOVE            # clear it or the menu stays dead after the scene
            if walks:
                restore += opcodes.set_triangle_flag_mask(255)   # restore with the enable, like the stock macro
    if then_warp is None:
        inner += restore
    # the DIRECTOR advance (#13): set_scenario/set_flags bytes INSIDE the once-gate (before the once-flag
    # set) -- the story advances exactly once, only when the scene actually played. Empty -> byte-identical.
    inner += end_writes
    if once_flag is not None:
        inner += _region.set_var(flag_class, once_flag, 1)
    after = b""
    if then_warp is not None:                         # a talk scene warps only when it played, as does a conditional one
        warp = _event.warp(int(then_warp), then_entrance, fade=True)
        if then_if:
            inner += _cutscene.warp_or_stay(then_if, warp, restore)
        elif talk:
            inner += warp
        else:
            after = warp
    body = (_region.if_block(_region.cond_not(flag_class, once_flag), inner) if once_flag is not None else inner) + after
    # the DIRECTOR gate (#13): a story-gate prologue (cutscene.early_return_unless, stacked for AND) FIRST --
    # outside its beat the scene (once-flag, warp and all) simply doesn't run. Empty -> byte-identical.
    return gate + body + opcodes.RETURN


def inject_conductor(data, steps, uid_by_name, txids, *, once_flag: int | None = None,
                     flag_class=_region.GLOB_BOOL, warmup: int = _cutscene.DEFAULT_WARMUP,
                     owns_control: bool = True, then_warp: int | None = None, say_flags: int = 128,
                     ate_mode: int | None = None,
                     tag_calls=None, join_tags=None, reserve_party_band: bool = False,
                     gate: bytes = b"", end_writes: bytes = b"", watchdog_flag: int | None = None,
                     lock_menu: bool = False, stay_locked: bool = False, talk_bits: tuple | None = None,
                     then_entrance: int | None = None, then_if: bytes = b"") -> bytes:
    """Seat the conductor as a single-function code entry and arm it via ``InitCode`` in Main_Init.
    Returns new .eb bytes. ``tag_calls`` (a dict ``step_index -> (uid, tag)``) maps each tag-kind step
    (walk/path/teleport/face_player) to its pre-generated per-actor tag; ``join_tags`` (``uid ->
    join_tag``) maps each PARALLEL-walking actor to its bare-RETURN join tag. ``then_warp`` ends the
    scene with a fade + ``Field()`` (parity with narration), arriving at ``then_entrance`` when given;
    with ``then_if`` only while that holds (:func:`build_body`).

    Activation PINS to the Main_Init insert path -- never a Wait filler -- so the conductor always ticks
    BEFORE the watchdog and the player entry (see THE TICK-ORDER LAW on :func:`inject_watchdog`; a
    conductor created after the player has its grant-catch spin starved to the full CONTROL_POLL_CAP).
    Activate the shared watchdog FIRST, conductors after (insert is LIFO -> conductors end up above it).

    ``reserve_party_band``: on a VERBATIM fork the donor's last 9 slots are the playable characters, so the
    conductor INSERTS just below them (``object.seat_entry``) -- keeping the band as the top slots and not
    perturbing the actors it addresses (which seat below the band before it, so their uids stay valid)."""
    body = build_body(steps, uid_by_name, txids, once_flag, flag_class=flag_class, warmup=warmup,
                      owns_control=owns_control, then_warp=then_warp, say_flags=say_flags,
                      ate_mode=ate_mode, tag_calls=tag_calls, join_tags=join_tags,
                      gate=gate, end_writes=end_writes, watchdog_flag=watchdog_flag,
                      lock_menu=lock_menu, stay_locked=stay_locked, talk_bits=talk_bits,
                      then_entrance=then_entrance, then_if=then_if)
    entry = bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + body
    out, slot = _object.seat_entry(data, entry, reserve_party_band=reserve_party_band)
    return edit.activate_block(out, opcodes.init_code(slot, 0))
