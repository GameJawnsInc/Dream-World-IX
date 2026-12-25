"""Field-ENTRY one-shot hooks -- the ``[[on_entry]]`` block.

A real FF9 field's entry cutscene runs from the field's OWN ``.eb`` (entry-0 + actor sequences), so a
``--verbatim`` fork already carries it. (NOT a C# ``NarrowMapList`` table -- that's the engine's per-field
camera-WIDTH table, no cutscene logic; the old "fires from NarrowMapList, the .eb can't carry it" framing
was a misread -- ``docs/FORK_FIDELITY.md`` #10.) This block is for a **synthesize** fork (which doesn't ship
the donor ``.eb``) and for ADDING a new gated entry beat: fire a lightweight beat (a narration ``message``
and/or story-state writes) the moment the player ENTERS the field, **once**, optionally **gated by the
story state** -- so a fork can fire "the entry cutscene the real field plays at scenario N".

It sits between the existing field-load levers, filling the gap each leaves:

* ``[startup]``    -- presets story state UNCONDITIONALLY on EVERY entry (the flat beat assert).
* ``[cutscene]``   -- a control-locked ordered SEQUENCE (actor choreography), fires once, but UNGATED.
* ``[[event]]``    -- fires on a TREAD / talk zone, not on entry.
* ``[[on_entry]]`` -- fires on field LOAD, **gated by ``requires_flag`` / ``requires_scenario``**, once.

The gating is the new capability: neither ``[startup]`` (unconditional) nor ``[cutscene]`` (ungated)
can say "fire this beat only when the ScenarioCounter is N / story bit B is set".

It arms like a narration cutscene (:func:`ff9mapkit.content.cutscene.inject_cutscene`): a standalone
code entry run by an ``InitCode`` in Main_Init. So it runs at field load, *before* Main_Init re-enables
control -- which is why it has **no movement gate** (an event's ``MOVEMENT_GATE`` would never pass
here, since usercontrol is still 0). A ``message`` beat reuses the cutscene's reorder-``Wait`` +
``DisableMove`` / ``EnableMove`` dance so the window shows cleanly during the entry fade and the player
can't wander while it's up.

Byte-identical when absent: a field with no ``[[on_entry]]`` blocks injects nothing.
"""
from __future__ import annotations

import struct

from .. import flags as _flags
from .. import items as _items
from ..eb import EbScript, edit, opcodes
from . import region as _region
from . import cutscene as _cutscene
from . import startup as _startup

# Auto once-flag band for a single-field build (a campaign member must pass an explicit `flag = N` --
# its per-member block is fully reserved for cutscene/events/choices). In the safe-band auto bands,
# clear of the event/cutscene/choice/[ate] lanes (the map lives in flags.py; the legacy 8300 base sat
# INSIDE the stock Mognet mailbox slot bytes -- a live save-corrupter).
ONENTRY_FLAG_BASE = _flags.AUTO_ONENTRY_BASE


def scenario_gate(value: int) -> bytes:
    """``ifnot (ScenarioCounter == value) { return }`` -- the entry-condition prologue. Same shape as
    :func:`ff9mapkit.content.region.flag_gate` but tests the save-backed UInt16 ScenarioCounter
    (``GLOB_UINT16`` at byte 0) for equality: push ``SC == value``; if TRUE skip the early ``return``."""
    cond = _region.cond_eq(_region.GLOB_UINT16, _startup.SCENARIO_BYTE, int(value))
    return cond + bytes([_region.JMP_TRUE]) + struct.pack("<h", 1) + opcodes.RETURN


def entrance_gate(entrances) -> bytes:
    """``ifnot (FieldEntrance in entrances) { return }`` -- gate a hook on HOW the player arrived
    (the ``D8:2`` arrival-entrance var every kit warp sets before ``Field()``). One ``if == e skip``
    per value, all landing past the shared early ``return`` -- the beat fires only for a matching
    arrival and burns no once-flag otherwise. This is also what keeps a locked-arrival unlock hook
    OUT of a plain entry: two concurrent entry beats' lock brackets interleave (the first EnableMove
    frees the player mid-scene -- the WINSTYLE intro-dim leak, in-game 2026-08-03), so the unlock
    beat must not run alongside a load cutscene."""
    vals = [int(e) for e in ((entrances,) if isinstance(entrances, int) else entrances)]
    conds = [_region.cond_eq(_region.GLOB_INT16, _region.FIELD_ENTRANCE_IDX, v) for v in vals]
    hop = 3                                        # JMP_TRUE + i16
    out = b""
    for i, cond in enumerate(conds):
        rest = sum(len(c) + hop for c in conds[i + 1:]) + 1          # + the shared RETURN
        out += cond + bytes([_region.JMP_TRUE]) + struct.pack("<h", rest)
    return out + opcodes.RETURN


SET_CHARACTER_LEVEL = 0x113    # Memoria: SetCharacterLevel(character, level) -- rebuilds the stats for that level
SET_HP, SET_MP = 0xF1, 0xF2    # SetHP / SetMP(character, value); 9999 / 999 mean "to maximum"
FULL_HP, FULL_MP = 9999, 999
LEVEL_MIN, LEVEL_MAX = 1, 99
HEALABLE_MAX = 7               # SetHP/SetMP are sent for the eight main characters only (see set_level)


def set_level(char_id: int, level: int) -> bytes:
    """Set a character straight to ``level``, at full HP and MP.

    ``SetCharacterLevel`` (``FF 13``, two 3-byte operands) is ``ff9play.FF9Play_Build(player, level, false,
    false)``: experience becomes exactly that level's threshold, and strength, speed, magic, spirit, maximum
    HP/MP and magic stones are rebuilt for it. It leaves CURRENT HP/MP where they were (a level-1 character's),
    so ``SetHP 9999`` / ``SetMP 999`` (the engine's "to maximum" values, the ones every stock inn sends) follow.

    The heal is sent only for the eight main characters (old index 0-7), the range a stock rest sends and the
    kit's Tent row has played: the engine also writes a "sub character" three ids up, which need not exist for
    Beatrix, the Tantalus three or a custom character. Those get the level alone; rest them at a save point.
    """
    out = opcodes.encode(SET_CHARACTER_LEVEL, int(char_id), int(level))
    if 0 <= int(char_id) <= HEALABLE_MAX:
        out += opcodes.encode(SET_HP, int(char_id), FULL_HP) + opcodes.encode(SET_MP, int(char_id), FULL_MP)
    return out


SET_CHARACTER_EQUIPMENT = 0x112    # Memoria: SetCharacterEquipment(character, slot, item)
EQUIP_SLOTS = {"weapon": 0, "head": 1, "wrist": 2, "body": 3, "accessory": 4}   # the engine's own slot numbers


def set_equipment(char_id: int, slot: int, item_id: int) -> bytes:
    """Put ``item_id`` on a character, in ``slot`` (0-4: weapon, head, wrist, body, accessory).

    ``SetCharacterEquipment`` (``FF 12``, three 3-byte operands) is ``player.equip.Change(slot, item)`` and then
    ``FF9FEqp_UpdatePlayer(player)``: the piece that was worn goes into the bag, one of the new piece comes out
    of the bag (if the bag holds none it is worn all the same: nothing is checked), and the character's stats
    and the abilities its gear lends are worked out again. The engine checks neither that the item fits the
    slot nor that the character can wear it; the kit's lint does, when it can read the install's item tables.
    """
    return opcodes.encode(SET_CHARACTER_EQUIPMENT, int(char_id), int(slot), int(item_id))


LEARN_ABILITY = 0xF4               # LearnAbility(character, ability): both operands are one byte
ABILITY_MAX = 255                  # 0-191 = the action ability AA:n, 192 + n = the support ability SA:n


def learn_ability(char_id: int, ability_id: int) -> bytes:
    """Let a character know an ability for good, without the gear that teaches it.

    ``LearnAbility`` (``F4``) is ``ff9abil.FF9Abil_SetMaster``: in this save the ability's AP becomes what it costs
    to master, on this character. Nothing in a mod folder changes, unlike ``[[learn]]``. An ability that is not on the
    character's own list is skipped by the engine without a word; the kit's lint says so when it can read the
    install's lists. A support ability is known, not switched on: that stays the player's, with magic stones.
    """
    return opcodes.encode(LEARN_ABILITY, int(char_id), int(ability_id))


GIL_MAX = 9999999                  # the purse's own limit


def _missing(want: int, have: bytes) -> tuple:
    """``(the test have < want, the operand want - have)``: how much there is to add, worked out by the script."""
    # B_CONST is a signed 16-bit number; the engine's longer constant, B_CONST4, holds any amount of gil
    n = int(want)
    const = (bytes([_region.T_CONST]) + _region._i16(n) if n <= 0x7FFF
             else bytes([_region.T_CONST4]) + struct.pack("<i", n))
    return (bytes([_region.EXPR_OP]) + have + const + bytes([_region.T_LT, _region.T_END]),
            const + have + bytes([_region.T_MINUS, _region.T_END]))


def top_up_item(item_id: int, want: int) -> bytes:
    """``if (GetItemCount(item) < want) { AddItem(item, want - GetItemCount(item)) }``: the bag holds at least
    ``want`` of it afterwards, and what is there already counts. The test is needed: a party that has more would
    lose the difference (the engine's bag counts in bytes, and adding a negative number takes away)."""
    have = bytes([_region.T_CONST]) + _region._i16(int(item_id)) + bytes([_region.T_ITEMCOUNT])
    short, need = _missing(want, have)
    return _region.if_block(short, opcodes.encode(0x48, int(item_id), need, arg_flags=0b10))


def top_up_gil(want: int) -> bytes:
    """``if (GetGil < want) { AddGil(want - GetGil) }``: the purse holds at least ``want`` afterwards."""
    short, need = _missing(want, _region.push_sysvar(_region.SYSVAR_GIL))
    return _region.if_block(short, opcodes.encode(0xCE, need, arg_flags=0b1))


def on_entry_body(*, message_txid: int | None = None, set_flag_pairs=(), scenario: int | None = None,
                  item_pairs=(), gil: int | None = None, level_pairs=(), equip_triples=(),
                  learn_pairs=(), take_pairs=(), top_up: bool = False,
                  once_flag: int | None = None, requires_flag: int | None = None,
                  requires_set: bool = True, requires_scenario: int | None = None,
                  message_window: int = 1, message_flags: int = 128,
                  message_actor_uid: int | None = None, message_dim=False,
                  message_dim_tint=None, message_lock: bool = True,
                  grant_control: bool = False, entrance=None) -> bytes:
    """The bytecode for ONE on-entry hook (no entry/return wrapper beyond the trailing ``RETURN``).

    Shape::

        [ifnot requires_flag { return }]          # optional story-bit gate
        [ifnot SC == requires_scenario { return }] # optional beat gate
        if (!once_flag) {                          # once -- omitted when once_flag is None (fires every entry)
            once_flag = 1                          # dedup BEFORE the beat (treasure-chest convention)
            [Wait(2); DisableMove]                 # only when there's a message (lock outlives Main_Init's EnableMove)
            [WindowSync(message_txid)]             # the narration beat
            <set_scenario>; <set_flags...>         # the story-state advance
            <set_level...>                         # per-entry starting levels (level, then full HP/MP)
            <learn_ability...>                     # abilities known from the start
            <give_item...>; <give_gil>             # per-entry starting bag/gil (scripted, not the global CSV);
                                                   #   top_up: up to those amounts, counting what is there
            <set_equipment...>                     # per-entry starting gear (after the bag it may come from)
            <take_item...>                         # out of the bag again (after the gear that went into it)
            [EnableMove]
        }
        return

    The gates sit OUTSIDE the once-block, so a hook whose condition isn't met yet returns without
    spending its once-flag -- it can still fire on a LATER entry once the beat is reached. Returns
    ``b""``-safe building blocks only; raises nothing."""
    gates = b""
    if entrance is not None:
        gates += entrance_gate(entrance)
    if requires_flag is not None:
        gates += _region.flag_gate(_region.GLOB_BOOL, int(requires_flag), require_set=requires_set)
    if requires_scenario is not None:
        gates += scenario_gate(int(requires_scenario))

    writes = b""
    if scenario is not None:
        writes += _region.set_var(_region.GLOB_UINT16, _startup.SCENARIO_BYTE, int(scenario))
    for idx, val in set_flag_pairs:
        writes += _region.set_var(_region.GLOB_BOOL, int(idx), 1 if val else 0)
    # Per-entry STARTING LEVELS: inside the once-block like the bag, and for a harder reason -- a second run
    # would put a character who has since levelled up back to the start.
    for char_id, level in level_pairs:
        writes += set_level(int(char_id), int(level))
    for char_id, ability_id in learn_pairs:
        writes += learn_ability(int(char_id), int(ability_id))
    # Per-entry STARTING ITEMS (a journey's per-destination bag/gil, scripted -- not the mod-GLOBAL
    # New-Game CSV that a whole hub shares). They sit inside the once-block, so they're given exactly
    # ONCE per save (the once-flag dedups), and behind the optional requires_scenario beat gate.
    if item_pairs or gil is not None:
        from . import event as _event
        for item_id, count in item_pairs:
            writes += (top_up_item(_items.resolve(item_id), int(count)) if top_up
                       else _event.give_item(item_id, int(count)))
        if gil is not None:
            writes += top_up_gil(int(gil)) if top_up else _event.give_gil(int(gil))
    # Per-entry STARTING GEAR: after the bag, so a piece this same hook gives is there to be worn, and inside
    # the once-block, because a second run would undo whatever the player has changed since.
    for char_id, slot, item_id in equip_triples:
        writes += set_equipment(int(char_id), int(slot), int(item_id))
    # OUT OF THE BAG, last: a piece that the starting gear has just replaced lies in it by now. The engine takes
    # as many as there are and no more.
    for item_id, count in take_pairs:
        writes += opcodes.remove_item(_items.resolve(item_id), int(count))

    if message_txid is not None:
        from . import event as _event
        win_op = _event.message(int(message_txid), window=int(message_window),
                                flags=int(message_flags), actor_uid=message_actor_uid,
                                dim=message_dim, dim_tint=message_dim_tint)
    else:
        win_op = b""
    actions = win_op + writes
    if message_txid is not None and message_lock:
        # mirror the narration cutscene: yield a couple of frames so the lock outlives Main_Init's
        # own EnableMove (which runs in the first frame after this InitCode), then lock for the window.
        # message_lock=False is the passive-banner opt-out (stock's 6 lock-free WindowAsync banners):
        # the beat shows with the player free to walk -- no reorder dance needed.
        inner = (opcodes.wait(_cutscene.REORDER_WAIT) + opcodes.DISABLE_MOVE + actions
                 + opcodes.ENABLE_MOVE)
    else:
        inner = actions

    if once_flag is not None:
        core = _region.if_block(_region.cond_not(_region.GLOB_BOOL, int(once_flag)),
                                _region.set_var(_region.GLOB_BOOL, int(once_flag), 1) + inner)
    else:
        core = inner
    if grant_control:
        # the ARRIVE-LOCKED grant ([player] locked_entrances): the field-entry grant was entrance-
        # gated away, so THIS hook owns handing control back -- unconditionally, OUTSIDE the once
        # block (a revisit that skips the once'd beat must still grant, or the player arrives frozen
        # forever). The stock enable-macro shape: re-arm the MAP-158 latch (Main_Reinit's re-affirm
        # reads it), EnableMove, unmask the walkmesh triangles, EnableMenu.
        core += (_region.set_var(_region.MAP_BOOL, 158, 1) + opcodes.ENABLE_MOVE
                 + opcodes.encode(0x27, 255) + opcodes.ENABLE_MENU)
    return gates + core + opcodes.RETURN


def inject_on_entries(data, hooks, *, spawn_wait_n: int = 2, spawn_wait_occurrence: int = 0):
    """Inject any number of on-entry hooks. Each becomes a standalone code entry (the body from
    :func:`on_entry_body`) armed by an ``InitCode`` in Main_Init -- the proven narration-cutscene
    arming: an ``InitCode`` takes the place of a Main_Init ``Wait`` filler, and is INSERTED at the start
    of Main_Init once the fillers are spent (:func:`ff9mapkit.eb.edit.activate`).

    THE HOOKS START IN THE ORDER OF THE LIST. The engine runs entries in the order in which Main_Init starts
    them, and a later hook may need what an earlier one did (HG_LIFT: the gear that the first swaps is taken out
    of the bag by the second). Inserted one by one at the start they would run backwards, as they did in the
    game on 2026-12-25. So those that find no filler go in together, and they are the FIRST of the list: the
    fillers come later in Main_Init.

    ``hooks`` is a list of dicts with the resolved keys of :func:`on_entry_body` (``message_txid``,
    ``set_flag_pairs``, ``scenario``, ``once_flag``, ``requires_flag``, ``requires_set``,
    ``requires_scenario``). Returns new ``.eb`` bytes; a no-op (input unchanged) when ``hooks`` is empty."""
    hooks = list(hooks)
    if not hooks:
        return data if isinstance(data, (bytes, bytearray)) else data.to_bytes()
    out = data if isinstance(data, (bytes, bytearray)) else data.to_bytes()
    starts = []
    for h in hooks:
        body = on_entry_body(**h)
        entry = bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + body
        slot = EbScript.from_bytes(out).first_free_slot()
        out = edit.append_entry(out, slot, entry)
        starts.append(opcodes.init_code(slot, 0))
    fillers = sum(ins.imm(0) == spawn_wait_n for ins in
                  edit.find_instrs(EbScript.from_bytes(out), edit.WAIT_OP, entry_index=0, func_tag=0))
    inserted = max(0, len(starts) - max(0, fillers - spawn_wait_occurrence))
    for start in starts[inserted:]:
        out = edit.activate(out, start, spawn_wait_n=spawn_wait_n, spawn_wait_occurrence=spawn_wait_occurrence)
    if inserted:
        out = edit.activate_block(out, b"".join(starts[:inserted]))
    return out
