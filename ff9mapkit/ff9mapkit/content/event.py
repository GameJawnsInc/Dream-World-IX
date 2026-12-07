"""One-shot field EVENTS -- walk-into-a-zone triggers that fire authored logic, optionally once.

This is the conditional-region primitive (:mod:`ff9mapkit.content.region`) cashed in as authorable
content. An event is a region whose ``_Range`` runs a composed sequence -- show a message, give an
item / gil, set a story flag -- gated by a GlobBool so an ``once`` event (a looted chest, a one-time
line, an ATE) never re-fires. Same shape the real game uses for treasure (decoded from a real chest
handler: ``AddItem`` + a "received X" ``WindowSync``) and the same flag-gated ``if (!done){..;
done=1}`` the camera-switch zones use.

Compose a body from the part builders (:func:`message` / :func:`give_item` / :func:`give_gil` /
:func:`set_flag`); :func:`inject_events` adds any number of events through a SINGLE arming entry (so
they don't each consume a Main_Init ``Wait`` filler).
"""

from __future__ import annotations

import struct

from .. import flags as _flags
from .. import items as _items
from ..eb import EbScript, edit, opcodes
from . import folklore as _folklore
from . import region as _region

# 'once' flags live in the SAVE-PERSISTENT Global bool (region.GLOB_BOOL) so a looted chest / one-time
# event stays done across field reloads + saves. The single-field default band lives in the provably-
# safe custom band (flags.AUTO_EVENT_BASE -- the band map + why it moved off the legacy 8000 base are
# documented there); override per event with `flag = N`.
EVENT_FLAG_CLASS = _region.GLOB_BOOL
EVENT_FLAG_BASE = _flags.AUTO_EVENT_BASE

# THE CONTROL LOCK (studies/movement/SURVEY.md): the engine has NO dialog lock -- a window only blocks
# the CALLING object's script thread, and the player walks freely under any window unless the script
# says otherwise. Stock says otherwise on 1,108/1,108 window-bearing talk handlers (100.0%), so a
# locked bracket is the faithful default for anything that opens a BLOCKING window; the only lock-free
# stock windows are 6 passive WindowAsync banners (the `lock = false` idiom).
PLAYER_UID = 250            # the controlled player's runtime uid (RunScriptSync target)
LOCK_DISPATCH_LEVEL = 2     # the RunScriptSync level the real jump/ladder/forced-ATE triggers use
# Player-entry func tags for LOCKED TREAD-event bodies -- clear of the ladder climbs (17+), the
# conductor walk tags (20+, the player can be a cast actor), the forced-ATE tag (38) and jumps (40+).
EVENT_LOCK_TAG_BASE = 60


def lock_bracket(body: bytes, *, menu: bool = False) -> bytes:
    """``DisableMove; [DisableMenu;] body; [EnableMenu;] EnableMove`` -- the kit's control bracket
    (stock's shape minus the MAP-latch macro a kit field doesn't maintain; the same proven bare
    bracket the choice/shop/savepoint lanes ship). ``menu`` adds the savepoint's DisableMenu pair --
    note a bare DisableMove already suppresses the menu WHILE locked (UCOFF force-disables it);
    the menu pair is for keeping the suppression explicit and stock-shaped.

    ⚠ ONLY for bodies that run in a normal object thread: a tag-3 press body, an NPC talk body, a
    code entry. NEVER inline in a region TAG-2 (tread) body -- a tread body's blocking ops stop
    ticking under its own lock (the in-game forced-ATE freeze); use :func:`locked_dispatch` there."""
    if menu:
        return (opcodes.DISABLE_MOVE + opcodes.DISABLE_MENU + body
                + opcodes.ENABLE_MENU + opcodes.ENABLE_MOVE)
    return opcodes.DISABLE_MOVE + body + opcodes.ENABLE_MOVE


def locked_dispatch(tag: int, *, menu: bool = False, player_uid: int = PLAYER_UID) -> bytes:
    """The TREAD-safe lock: ``DisableMove; [DisableMenu;] RunScriptSync(player, tag); [EnableMenu;]
    EnableMove`` -- the body itself lives in a player-entry func (whose Waits/windows tick regardless
    of the lock). Byte-shape of the proven jump/ladder tread dispatch (jump.py)."""
    call = opcodes.run_script_sync(LOCK_DISPATCH_LEVEL, int(player_uid), int(tag))
    if menu:
        return (opcodes.DISABLE_MOVE + opcodes.DISABLE_MENU + call
                + opcodes.ENABLE_MENU + opcodes.ENABLE_MOVE)
    return opcodes.DISABLE_MOVE + call + opcodes.ENABLE_MOVE


# THE DIM BRACKETS -- stock's fade-around-window READING presentations, censused across all 817
# field scripts (studies/messages/SURVEY.md; 241 bracket sites, ~10 shapes distilled to the 4 with
# distinct feels + real breadth). Engine truth (EventEngine.DoEventCode.cs:632-648, SceneDirector):
# FadeFilter's MODE only contributes bit 1 (&2 -> the SUBTRACTIVE channel, else ADDITIVE -- two
# independent shader globals); the INTENSITY arg is read and DISCARDED; the fader is a full-screen
# UI panel drawn ABOVE normal dialog depth (54-68), and RaiseWindows' +22 is what lifts a window's
# text over it -- which is why every bright-text bracket carries the raise, and why "blackout"
# omits it ON PURPOSE (the text is meant to emerge WITH the scene as the restore lifts).
#
#   letter       Mognet mail (100 sites / 50 fields; field 1865 = the kit's byte donor): warm
#                blackout in (2,24,tint / tint R=G, B=R+20..50 -- nine per-field tints ship,
#                220,220,250 is the Alexandria/Dali family), text bright on top, restore out.
#   voice        the disembodied-voice dim (Memoria "A place of memories...", the Oeilvert record,
#                Kuja in the Palace dungeon, ~40 sites): the window opens and RAISES FIRST, then
#                the dim ramps in UNDER the already-bright text (2,15,64-grey), restore 7,15.
#   inscription  the plaque/monument read (Berkmea monument 804 + siblings): a SUBTLE grey
#                (2,8,96-grey), and the out-half is a mode-2 CROSS-FADE back (2,8,0,0,0), not the
#                hard channel restore -- the gentlest of the family. Fits a pressed sign.
#   blackout     Eiko's Ipsen-and-Colin story (1609 Mdn. Sari/Cove): hard cut to black (6,8,white
#                sub), the window opens INVISIBLE under it, and the restore fades scene + text in
#                TOGETHER -- NO RaiseWindows, deliberately.
#
# `dim_tint` overrides the in-fade colour (the letter's nine stock tints; the grey-depth family:
# Garland 32,32,32 / Soulcage 48,48,48 / eavesdrop 100,100,100 / Necron 128,128,128).
# Intensity stays the literal 255 for byte-parity with the mognet donor.
DIM_STYLES = {
    #             in-fade              wait  raise  out-fade           out-wait
    "letter":      ((2, 24, 255, 220, 220, 250), 16, True,  (7, 16, 255, 0, 0, 0), 16),
    "inscription": ((2, 8, 255, 96, 96, 96),     10, True,  (2, 8, 255, 0, 0, 0),  8),
    "blackout":    ((6, 8, 255, 255, 255, 255),  9,  False, (7, 16, 255, 0, 0, 0), 16),
    "voice":       ((2, 15, 255, 64, 64, 64),    15, True,  (7, 15, 255, 0, 0, 0), 15),
}
DIM_DEFAULT = "letter"


def resolve_dim(value):
    """Normalize an author ``dim`` value: falsy -> None, ``True`` -> :data:`DIM_DEFAULT`, a name ->
    itself (validated against :data:`DIM_STYLES`)."""
    if not value:
        return None
    name = DIM_DEFAULT if value is True else str(value).strip().lower()
    if name not in DIM_STYLES:
        raise ValueError(f"unknown dim style {value!r} -- one of {', '.join(sorted(DIM_STYLES))} "
                         f"(or true = {DIM_DEFAULT})")
    return name


def dim_bracket(window: int, flags: int, text_id: int, actor_uid: int | None = None,
                style: str = DIM_DEFAULT, tint=None) -> bytes:
    """One stock reading bracket around a window (see :data:`DIM_STYLES`): CalcScreenPos(player) +
    the in-fade + Wait, the window (``WindowAsync``, +RaiseWindows per the style), ``WaitWindow``,
    then the out-fade + Wait. The ``voice`` style flips the order engine-faithfully: window + raise
    FIRST, then the dim ramps in under the text. ``WaitWindow`` keeps the net semantics synchronous.
    ``tint`` (an (r, g, b)) overrides the in-fade colour."""
    fade_in, wait_in, raise_win, fade_out, wait_out = DIM_STYLES[style]
    if tint is not None:
        r, g, b = (int(v) for v in tint)
        fade_in = fade_in[:3] + (r, g, b)
    if actor_uid is not None:
        win_op = opcodes.window_async_ex(int(actor_uid), window, flags, text_id)
    else:
        win_op = opcodes.window_async(window, flags, text_id)
    raise_op = opcodes.encode(0x8E) if raise_win else b""
    dim_in = opcodes.encode(0xA9, 250) + opcodes.encode(0xEC, *fade_in) + opcodes.wait(wait_in)
    close = (opcodes.encode(0x54, int(window))            # WaitWindow: the player reads + dismisses
             + opcodes.encode(0xA9, 250) + opcodes.encode(0xEC, *fade_out) + opcodes.wait(wait_out))
    if style == "voice":
        # the donor order (Memoria/Oeilvert): text up + raised FIRST, dim ramps in under it
        return win_op + raise_op + dim_in + close
    if style == "blackout":
        # the donor order (1609): black FIRST, window opens under it (no raise), then the restore
        # lifts scene + text together -- the out-fade runs BEFORE the read-wait
        return (dim_in + win_op + opcodes.wait(4)
                + opcodes.encode(0xA9, 250) + opcodes.encode(0xEC, *fade_out) + opcodes.wait(wait_out)
                + opcodes.encode(0x54, int(window)))
    return dim_in + win_op + raise_op + close


def message(text_id: int, *, window: int = 1, flags: int = 128, actor_uid: int | None = None,
            dim=False, dim_tint=None) -> bytes:
    """Body part: open a dialogue window (WindowSync) showing text ``text_id``.

    ``actor_uid`` (not None) attributes the window to that object instead of the executing entity --
    ``WindowSyncEx`` (0x95), stock's own cutscene form: the tail points at the named actor and the
    camera treats them as the speaker. Attribution only takes effect with the bubble bit set
    (``flags & 128``); validate enforces that pairing. ``dim`` (``True`` or a :data:`DIM_STYLES`
    name) swaps the whole presentation for that stock reading bracket (:func:`dim_bracket`);
    ``dim_tint`` overrides its in-fade colour."""
    style = resolve_dim(dim)
    if style:
        return dim_bracket(window, flags, text_id, actor_uid, style=style, tint=dim_tint)
    if actor_uid is not None:
        return opcodes.window_sync_ex(int(actor_uid), window, flags, text_id)
    return opcodes.window_sync(window, flags, text_id)


# --------------------------------------------------------------- THE TURBO-PROOF POLLED WINDOW ---
# Field-event input bits (EventInput.cs:537-562). Kept here because this is the one module that
# emits a poll for the WINDOW lane; content/region.py owns the region-trigger masks (SELECT/START)
# and content/numinput.py the stepper's directional set.
KEY_CANCEL = 0x10000        # EventInput.Cancel   (65536)
KEY_CONFIRM = 0x20000       # EventInput.Confirm  (131072)
KEY_SPECIAL = 0x80000       # EventInput.Special  (524288 -- the "Moogle"/menu-extra button)
#: Confirm | Cancel | Special = 720896 -- STOCK'S OWN dismissal mask, the most common one in the
#: corpus (1,710 of the 2,034 poll-adjacent async window sites across 115 shipping fields).
KEY_DISMISS = KEY_CONFIRM | KEY_CANCEL | KEY_SPECIAL

POLL_DEBOUNCE = 8   # frames swallowed before the poll arms -- field 2950's readout precedent. The
                    # confirm that PICKED the menu row is a live sKeyOn edge; too short and the page
                    # closes on open (indistinguishable in-game from the turbo bug).
POLL_WAIT = 1       # frames per poll iteration (stock's do/while body)
POLL_SETTLE = 4     # frames after the close, before the caller re-opens anything


def polled_window(text_id: int, *, window: int = 1, flags: int = 0, mask: int = KEY_DISMISS,
                  debounce: int = POLL_DEBOUNCE, poll_wait: int = POLL_WAIT,
                  settle: int = POLL_SETTLE) -> bytes:
    """A window the PLAYER dismisses and TURBO CANNOT -- open async, hold, spin on a real button
    edge, close. The blocking :func:`message` (``WindowSync``) cannot be made turbo-proof from TOML;
    this shape can, and it is what a page a player must actually READ has to use.

    Emits, byte-exactly (32 bytes at the defaults)::

        WindowAsync(win, flags, text_id)     ; 0x20 -- MESN returns 0, non-blocking
        Wait(debounce)                       ; swallow the confirm edge that opened this
      poll:
        05 { const4(mask) B_KEYON }          ; the press EDGE, not held state
        JMP_IF done                          ; 0x03
        Wait(poll_wait)
        JMP poll                             ; 0x01 -- SIGNED; JMP_IFNOT (0x02) is unsigned/forward-only
      done:
        CloseWindow(win)                     ; 0x21
        Wait(settle)

    WHY EACH PIECE, and none of it is boilerplate:

    * **ASYNC, not sync.** The text side of this shape carries ``[NFOC]``, which sets
      ``Dialog.FlagButtonInh`` -- so no press can ever dismiss the Dialog, and a blocking
      ``WindowSync`` would sit on ``gCur.wait == 254`` forever (EBin.cs:137-148). Nothing here emits
      ``WaitWindow`` (0x54) either, so that hang is structurally unreachable on this path.
    * **The style refusal.** ``flags`` must resolve OUTSIDE arm B's predicate (Auto/Transparent) --
      see THE TURBO-INJECTION LAW in :mod:`content.text`. ``B_KEYON`` itself sets
      ``VoicePlayer.scriptRequestedButtonPress`` (EBin.cs:1080), so THIS VERY LOOP arms the injector;
      with an Auto/Transparent window open, ``UIKeyTrigger.cs:986-987`` writes a Confirm straight
      into ``ETb.sKey``/``EventInput`` and the loop reads a press nobody made. That is the one guard
      that can be made unrepresentable rather than merely linted, so it raises here.
    * **The edge, not the level.** ``B_KEYON`` is the press edge (``sKeyOn = inputs & ~sKey``,
      ETb.cs:50-77); ``B_KEY`` would re-trigger on a held button and close the page instantly.
    * **The back-hop is 0x01.** ``JMP_IFNOT`` (0x02) reads its operand UNSIGNED via ``getUShortIP``
      and can only go forward (eb/labelasm.py:40).

    THE SHAPE IS STOCK-COMMON, not an invention: 2,034 ``WindowAsync``-then-``IsButton``-poll sites
    across 115 shipping fields. Field 2950 (Chocobo's Forest) is the verbatim readout precedent --
    ``SetTextVariable ; WindowAsync(1, 0, 301) ; Wait(8) ; while(!IsButton) Wait(1) ; CloseWindow(1)``
    -- and field 407's moogle menu is the async-selector one. Stock's own flags histogram over those
    sites matches the engine's design: polled windows at flags 0/8 are READOUTS and MENUS."""
    from ..eb import exprasm as _exprasm
    from ..eb.labelasm import JMP, JMP_IF, asm, label
    from . import text as _text
    flags = int(flags)
    if _text.turbo_injectable(flags):
        raise ValueError(
            f"polled_window: window style {flags} resolves to {_text.window_style_of(flags)}, which "
            f"is INSIDE ShouldTurboDialog arm B's predicate (UIKeyTrigger.cs:984). This loop arms "
            f"that injector itself -- B_KEYON sets VoicePlayer.scriptRequestedButtonPress "
            f"(EBin.cs:1080) -- so the engine would write a Confirm into the script's own input "
            f"stream and the poll would exit on frame 1 with no press. Use a poll-safe style: "
            f"plain (0), notail (4), mognet (8), ate (64) or bubble_notail (132).")
    if not 0 < int(mask) <= 0x3FFFFFF:
        raise ValueError(
            f"polled_window: button mask {mask} is outside EventInput's 26-bit space "
            f"(ETb.GetInputs masks & 0x3FFFFFF, ETb.cs:50-77) -- an empty mask never exits the poll "
            f"and the field hangs with a window nobody can close")
    return asm([
        opcodes.window_async(int(window), flags, int(text_id)),
        opcodes.wait(int(debounce)),
        label("poll"),
        bytes([_region.EXPR_OP]) + _exprasm.assemble(f"const4({int(mask)}) B_KEYON B_EXPR_END"),
        (JMP_IF, "done"),
        opcodes.wait(int(poll_wait)),
        (JMP, "poll"),
        label("done"),
        opcodes.close_window(int(window)),
        opcodes.wait(int(settle)),
    ])


def item_pair(value) -> tuple:
    """``(item, count)`` of a ``give_item`` / ``remove_item`` value on an ``[[event]]`` or a ``[[choice]]``
    option: ``[item]`` or ``[item, count]``, the count as written (callers ``int()`` it; 1 when absent).

    Any other shape raises ValueError (the caller names the key). The readers used to INDEX whatever they
    were given, so a bare ``give_item = "236"`` compiled as item ``"2"`` with count ``int("3")`` -- while
    Check resolved only its first character and passed it. A ``[[chest]]``'s ``item`` is another key with
    its own reader (``build._chest_item_count``): a bare item IS valid there."""
    if not isinstance(value, list) or not value:
        raise ValueError(f'must be a list, e.g. ["Potion", 1] -- got {value!r}')
    return value[0], (value[1] if len(value) > 1 else 1)


def give_item(item_id, count: int = 1) -> bytes:
    """Body part: AddItem(item, count). ``item_id`` may be a numeric id OR a name ("Potion") --
    resolved via :mod:`ff9mapkit.items` so authors don't have to memorize ids. Works for ANY item,
    including weapons/armor ("Excalibur") -- the engine renders the name in the "Received X" box."""
    return opcodes.add_item(_items.resolve(item_id), count)


def give_folklore(folklore_id, blocks=None) -> bytes:
    """Body part: grant a Folklore codex entry -- AddItem with the POOL-ENCODED key-item id
    (``256 + the 80-254 important id``; the engine's ``FF9Item_Add_Generic`` routes it to
    ``rare_item_obtained``). SILENT by design (0x48 shows no window/SFX/flag) and idempotent in-engine
    (the ownership set is a HashSet) -- pair with a ``message`` for a visible cue. ``folklore_id`` may
    be the entry's numeric id or its ``[[folklore]] name`` (resolved against ``blocks``, the field's
    own folklore list). Deliberately NOT routed through :mod:`ff9mapkit.items` (its resolver caps at
    regular ids 0-255 and would reject the pool encoding)."""
    return opcodes.add_item(_folklore.pool_id(_folklore.resolve(folklore_id, blocks)), 1)


def take_item(item_id, count: int = 1) -> bytes:
    """Body part: RemoveItem(item, count) -- the symmetric counterpart of :func:`give_item` (a trade,
    a quest-item consume). ``item_id`` may be a numeric id OR a name; the engine clamps to what's held."""
    return opcodes.remove_item(_items.resolve(item_id), count)


def give_gil(amount: int) -> bytes:
    """Body part: change the party's gil by ``amount`` -- positive ADDS (AddGil), negative SUBTRACTS
    (RemoveGil). The two opcodes both take an unsigned amount, so we pick by sign here (a negative
    ``amount`` would otherwise wrap to a huge ADD and max out gil)."""
    return opcodes.add_gil(amount) if amount >= 0 else opcodes.remove_gil(-amount)


def set_flag(flag_idx: int, value: int = 1, *, flag_class=EVENT_FLAG_CLASS) -> bytes:
    """Body part: set a GlobBool story flag (gate other content on it)."""
    return _region.set_var(flag_class, flag_idx, value)


def reveal_object(slot: int) -> bytes:
    """Body part: re-run an object's Init (``InitObject``). Used after :func:`set_flag` to make a
    flag-gated NPC appear (or vanish) LIVE in the same room -- its Init re-evaluates the gate with the
    flag's new value (without this, a gated NPC only updates on field re-entry, since Init runs once
    at spawn)."""
    return opcodes.init_object(slot, 0)


# RunSoundCode(265, 65535): the field-transition whoosh present byte-identically in EVERY real warp
# (verified in the airship 455<->457, the Dali innkeeper 351->352, Gargan Roo 950->914 talk handlers).
WARP_SOUND = (265, 65535)


# The proven field-transition fade-out, byte-identical to what ladders + gateways emit (and what the
# engine itself does on a worldmap entry): FadeFilter(mode 6 = SUB, 24f, target colour white) drives the
# screen to BLACK (SUB shows `screen - colour`, so colour=white => black), then Wait(25) holds until the
# fade has fully finished. Confirmed against SceneDirector.InitFade/ServiceFade + content.ladder.
WARP_FADE = (6, 24, 0, 255, 255, 255)


def warp(target: int, entrance: "int | None" = None, *, fade: bool = False) -> bytes:
    """Body part: warp the player to ``Field(target)``. Grounded in real *talk-handler* warps -- a Field
    op TRANSITIONS directly from an event / tag-3 _SpeakBTN context (unlike a bare Field in Main_Init,
    which no-ops -- see memory project_ff9_field_warp_pattern); 14+ shipping fields warp the player from a
    tag-3 handler this way (the Dali innkeeper, the airship, Gargan Roo...). Plays the transition sound,
    then warps. The warp TRANSITIONS AWAY, so this MUST be the LAST part of a body (anything after is
    unreachable).

    ``fade`` (default False) prepends the proven transition FADE-OUT (:data:`WARP_FADE` + ``Wait(25)``).
    This is what fixes the World-Hub "static screen on spawn": a bare ``Field()`` warp transitions with the
    SOURCE field still fully drawn, so the destination loads *in the clear* and you SEE its camera-init
    frames (the smooth-cam needs ~0.8s to wire up player-tracking -- ``FieldMap.SceneService3DScroll`` --
    during which the camera sits on the bare scene centre with the player off in a corner). Every real
    gateway/ladder/worldmap entry fades to black FIRST, so the destination loads black and its own reveal
    fade (and any ``[camera] entry_settle``) hides the wire-up. ``fade=True`` makes the choice-warp do the
    same. (The destination's reveal LERPs the SUB layer from white->black; if the source never set it to
    white, that reveal is a no-op and nothing is hidden -- which is exactly the bug.)

    ``entrance`` (when set) writes the ARRIVAL-ENTRANCE var (D8:2) before the warp, like a gateway
    (:func:`ff9mapkit.content.region.set_field_entrance`) -- the destination's player-init may switch on it
    to place the player. NOTE it is NOT a camera fix and is silently overridden by destinations whose
    Main_Init rewrites D8:2 on entry (e.g. the forked Ice Cavern sets D8:2=10000 up front); the fade is the
    camera fix. Default None = no entrance write."""
    pre = opcodes.fade_filter(*WARP_FADE) + opcodes.wait(25) if fade else b""
    if entrance is not None:
        pre += _region.set_field_entrance(int(entrance))
    return pre + opcodes.run_sound_code(*WARP_SOUND) + opcodes.field(int(target))


def set_scenario(value: int) -> bytes:
    """Body part: set the ScenarioCounter (the story beat) -- the save-backed gEventGlobal UInt16 @0.
    Reuses :func:`ff9mapkit.content.startup.startup_body` (story_flags' lever) so an event/choice can
    advance the beat (e.g. a hub journey-pick seeds the destination's beat before the warp)."""
    from . import startup as _startup
    return _startup.startup_body([], scenario=int(value))


def event_range_body(body: bytes, once_flag: int | None, flag_class=EVENT_FLAG_CLASS,
                     requires_flag: int | None = None, requires_set: bool = True,
                     space_item: int | None = None, movement_gate: bool = True,
                     space_count: int = 1) -> bytes:
    """The region ``_Range`` body for an event: a movement gate, an optional ``requires_flag`` story
    gate (the event only fires when that flag is in-state), then ``body`` -- gated
    ``if (!flag) { flag = 1; body }`` when ``once_flag`` is set, so it fires once. The once-flag is set
    BEFORE the body, matching FF9's treasure-chest convention (``if(!opened){ opened=1; reward; msg }``):
    the dedup flag lands the instant the event fires, before any (movement-unblocking) reward message --
    so it can't double-fire even if the reward window is left open.

    ``space_item`` (a chest nicety) wraps everything in ``if (GetItemCount(item) < 100 - space_count)
    { ... }`` so the reward is skipped (and the once-flag NOT set -> retryable) when the bag cannot take
    all ``space_count`` -- FF9's item-chest guard (``< 99`` for one item), with the space check OUTERMOST.
    The bag holds 99 of an item and AddItem drops the rest, so a check for one item would still lose
    the rest of a bigger gift.

    ``movement_gate=False`` (the ``trigger = "action"`` path): a PRESS-fired body (region tag 3) omits
    the tread path's ``ifnot IsMovementEnabled return`` prologue -- the press itself proves control,
    and the zone-[[choice]] action bodies ship without it (in-game proven: levers, the ferry)."""
    parts = [_region.MOVEMENT_GATE] if movement_gate else []
    if requires_flag is not None:
        parts.append(_region.flag_gate(flag_class, requires_flag, require_set=requires_set))
    if once_flag is not None:
        core = _region.if_block(_region.cond_not(flag_class, once_flag),
                                _region.set_var(flag_class, once_flag, 1) + body)
    else:
        # No once flag = the raw region trigger: tag 2 is LEVEL-triggered (the engine fires it every
        # frame the player treads the quad -- TreadQuad is a pure position test, no edge detection), so
        # a `once=false` message re-fires as soon as it closes while still inside. Correct for a
        # continuous effect; edge-triggered "once per visit" would need a leave-detecting re-arm zone.
        core = body
    if space_item is not None:                       # FF9 chest: only give if there's room (space outermost)
        core = _region.if_block(_region.cond_item_count_lt(space_item, 100 - int(space_count)), core)
    parts.append(core)
    parts.append(opcodes.RETURN)
    return b"".join(parts)


def inject_events(data, events, *, flag_class=EVENT_FLAG_CLASS, spawn_wait_n: int = 2,
                  spawn_wait_occurrence: int = 0, reserve_party_band: bool = False) -> bytes:
    """Inject many events through a single arming entry. ``events`` is a list of dicts with keys
    ``zone`` (corners), ``body`` (composed action bytes), ``once_flag`` (int or None).

    Each event becomes a region (appended, not auto-armed); one type-0 code entry then ``InitRegion``s
    them all and is activated once via ``InitCode`` over a Main_Init ``Wait`` filler -- so N events
    cost ONE filler, not N. ``reserve_party_band`` (the VERBATIM-fork path): every region AND the arm
    entry are seated BELOW the reserved party-character band. The arm's ``InitRegion`` targets the region
    SLOTS, which sit below the band and so are never shifted by a later below-band insert -> stay valid.

    A spec with ``"action": True`` (the ``[[event]] trigger = "action"`` lane) becomes a PRESS region
    instead of a tread region: func tag :data:`region.INTERACT_TAG` (3), fired on the action button
    while in the quad -- edge-triggered by the press, so it can NEVER re-fire in a loop, and a
    ``once = false`` action event is naturally repeatable with no gate flag at all (the repeatable
    sign). Its body omits the tread movement gate (the press proves control -- the zone-[[choice]]
    action shape, in-game proven).

    A spec with ``"retire_flag": N`` (a one-shot lever) defines its quad only while flag N is clear -- a solved
    puzzle stops creating its trigger on later visits, as stock does -- its "!" companion returns once N is set, and a
    locked PRESS body that leaves N set ends with ``TerminateEntry(255)`` after its EnableMove, so the spent zone (and the
    engine's own Steam "!" over any talkable quad) is gone the moment it is pulled -- the zone-[[choice]] lever's shape
    (commit 1f7789bcb).

    A spec with ``"lock": True`` holds player control for the body (stock's talk-handler law -- see
    :func:`lock_bracket`; ``"lock_menu"`` adds the DisableMenu pair). On a PRESS spec the bracket
    wraps the body inline (a tag-3 body is a normal thread). On a TREAD spec the body CANNOT run
    under its own lock inline (the tag-2 freeze), so it is grafted onto the PLAYER entry as a func
    (tags :data:`EVENT_LOCK_TAG_BASE`+) and the region emits :func:`locked_dispatch` -- the proven
    jump-tread shape. The once-latch stays in the region (it must fire the instant the zone trips).
    Returns new .eb bytes."""
    events = list(events)
    if not events:
        return data if isinstance(data, (bytes, bytearray)) else data.to_bytes()
    out = data if isinstance(data, (bytes, bytearray)) else data.to_bytes()
    region_slots = []
    lock_tag = EVENT_LOCK_TAG_BASE
    for ev in events:
        action = bool(ev.get("action"))
        body = ev["body"]
        retire = ev.get("retire_flag")
        if ev.get("lock"):
            menu = bool(ev.get("lock_menu"))
            if action:
                body = lock_bracket(body, menu=menu)
                if retire is not None:          # spent: end the region AFTER EnableMove (the player keeps control) --
                    body += _region.if_block(   # its quad and its talkable tag 3 go, so the engine's own "!" goes too
                        _region.cond_truthy(flag_class, int(retire)), opcodes.terminate_entry(255))
            else:
                from .ladder import find_player_entry
                pe = find_player_entry(EbScript.from_bytes(out))
                out = edit.add_function(out, pe, lock_tag, bytes(body) + opcodes.RETURN)
                body = locked_dispatch(lock_tag, menu=menu)
                lock_tag += 1
        if retire is not None and action:
            # a press that finds the flag ALREADY set (another option pulled it) ends the region there and then --
            # a bare `return` would leave the talkable quad, and the engine's "!", for the rest of the visit
            rb = (_region.if_block(_region.cond_truthy(flag_class, int(retire)),
                                   opcodes.terminate_entry(255) + opcodes.RETURN)
                  + event_range_body(body, ev.get("once_flag"), flag_class, None, True,
                                     space_item=ev.get("space_item"), movement_gate=False,
                                     space_count=ev.get("space_count", 1)))
        else:
            rb = event_range_body(body, ev.get("once_flag"), flag_class,
                                  ev.get("requires_flag"), ev.get("requires_set", True),
                                  space_item=ev.get("space_item"), movement_gate=not action,
                                  space_count=ev.get("space_count", 1))
        # a solved one-shot stops creating its quad (stock rule: InitRegion gated on the flag) and drops its "!" the
        init_body = bubble_gate = None          # moment the flag is set
        if retire is not None:
            init_body = _region.gated_set_region(ev["zone"], flag_class, int(retire))
            bubble_gate = _region.if_block(_region.cond_truthy(flag_class, int(retire)), opcodes.RETURN)
        out, slot = _region.inject_region(out, ev["zone"], rb, activate=False,
                                          tag=(_region.INTERACT_TAG if action else _region.RANGE_TAG),
                                          bubble=action and bool(ev.get("bubble")),
                                          bubble_gate=bubble_gate or b"", init_body=init_body,
                                          reserve_party_band=reserve_party_band)
        region_slots.append(slot)

    arm = b"".join(opcodes.init_region(s, 0) for s in region_slots) + opcodes.RETURN
    arm_entry = bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + arm
    from . import object as _object             # local: object imports region -> avoid the top-level cycle
    out, arm_slot = _object.seat_entry(out, arm_entry, reserve_party_band=reserve_party_band)
    out = edit.activate(out, opcodes.init_code(arm_slot, 0), spawn_wait_n=spawn_wait_n,
                        spawn_wait_occurrence=spawn_wait_occurrence)
    return out
