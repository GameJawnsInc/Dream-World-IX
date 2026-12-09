"""Add random-battle encounters to a field.

Appends a type-0 "code" entry whose function runs ``SetRandomBattles`` +
``SetRandomBattleFrequency``, and activates it from Main_Init via ``InitCode`` written over a
``Wait`` filler (shift-free). The battle scene id selects which encounter table is used (e.g.
67 = Evil Forest / the first, weakest battles). Frequency 0..255 (higher = more frequent).

NOTE: a field that hosts encounters also needs an after-battle reinit handler or the player
freezes on return — see :mod:`ff9mapkit.content.reinit`.

THE STORY-FLAG SWITCH (``gate``): random battles that run only while a story flag is clear (the
birds scatter when the boss falls) or only once it is set. The engine starts a random battle only
while the room's frequency is above zero (``EventEngine.ProcessEvents``: ``encratio > 0``), and
``SetRandomBattleFrequency(0)`` is how stock turns a room's battles off by story state. The shape
is copied from Fossil Roo/Entrance (field 1422), whose Main_Init sets its rate and then, on the
else arm of a test of a save-backed story bool (``Global.Bit[3243]``), sets it to 0. The kit
writes that two-armed test, :func:`rate_gate`, on every way into the room's script:

* the code entry's Init -- entering the room, and loading a save there (a load runs
  ``EventEngine.ReplaceLoadMap`` -> ``InitEvents``: fresh contexts, so the room starts cold and
  ``InitEncount`` has already put the rate at 0);
* the after-battle handler (entry-0 tag 10) -- a battle return COPIES the pre-battle context back
  (``sEventContext0.copy(sEventContext1)``, EventEngine.cs), rate included, then runs tag 10, so a
  flag set before the fight is applied there (the build passes :func:`rate_gate` to it);
* a per-frame watcher, the code entry's tag 1 -- ``L0: <rate_gate>; Wait(1); JMP L0``, the shape
  of field 1422's own code entry 1 (tag 0 ``RET``, tag 1 ``L0: if (...) {...}; Wait(1); JMP(L0)``).
  It is what covers a flag set WHILE THE PLAYER STANDS IN THE ROOM: a ``[behavior]`` ``battle``
  action writes its ``after`` story flags on the op after ``Battle``, in a unit thread that
  ``EnterBattleEnd`` keeps suspended until tag 10 has returned, so tag 10 still reads the flag clear.

Without ``gate`` the entry is byte-for-byte what it always was: one function, no watcher.
"""

from __future__ import annotations

from ..eb import EbScript, edit, opcodes
from . import region as _region

INIT_TAG = 0       # the code entry's setup: SetRandomBattles + the rate, once per room load
WATCH_TAG = 1      # the code entry's per-frame loop (the engine runs tag 1 when tag 0 returns)


def rate_gate(flag: int, require_set: bool, freq: int) -> bytes:
    """The room's rate for the flag's state NOW: ``if (Global.Bit[flag]) {A} else {B}``.

    ``require_set`` False (``requires_flag_clear``): ``A = SetRandomBattleFrequency(0)``,
    ``B = SetRandomBattleFrequency(freq)`` -- battles run while the flag is clear and stop once it is
    set. ``require_set`` True (``requires_flag``): the arms swap. ``Global.Bit`` is the save-backed
    bool every kit story gate tests (:func:`ff9mapkit.content.region.cond_truthy` on ``GLOB_BOOL``),
    and the two arms are :func:`ff9mapkit.content.region.if_else`, 17 bytes in all."""
    on = opcodes.set_random_battle_frequency(int(freq))
    off = opcodes.set_random_battle_frequency(0)
    cond = _region.cond_truthy(_region.GLOB_BOOL, int(flag))
    return _region.if_else(cond, on, off) if require_set else _region.if_else(cond, off, on)


def watch_loop(gate_bytes: bytes) -> bytes:
    """``L0: <gate_bytes>; Wait(1); JMP L0`` -- re-apply the rate every frame, field 1422's code-entry
    loop shape. Never returns (a returning tag 1 leaves the object idle: ``EventEngine.Return``)."""
    body = bytes(gate_bytes) + opcodes.wait(1)
    return body + _region.jump(-(len(body) + 3))   # JMP is relative to its own end (EBin.bra)


def _battle_entry(pattern: int, scenes, freq: int, gate=None) -> bytes:
    scenes = list(scenes)
    if len(scenes) != 4:
        raise ValueError("need exactly 4 battle scene ids")
    battles = opcodes.set_random_battles(pattern, *scenes)
    if gate is None:
        code = battles + opcodes.set_random_battle_frequency(freq) + opcodes.RETURN
        return _region.pack_entry_funcs([(INIT_TAG, code)], entry_type=0)
    flag, require_set = gate
    rate = rate_gate(flag, require_set, freq)
    return _region.pack_entry_funcs([(INIT_TAG, battles + rate + opcodes.RETURN),
                                     (WATCH_TAG, watch_loop(rate))], entry_type=0)


def inject_encounter(eb_bytes, *, scene: int, freq: int = 255, pattern: int = 1, scenes=None,
                     slot: int | None = None, spawn_wait_n: int = 2,
                     spawn_wait_occurrence: int = 0, gate=None) -> bytes:
    """Add encounters of ``scene`` (or an explicit 4-tuple ``scenes``) at ``freq``.

    ``gate`` = ``(flag index, require_set)`` -- the story-flag switch (module docstring): ``require_set``
    False runs the battles only while the flag is clear, True only once it is set. ``None`` (the
    default) injects exactly what this always did. The after-battle half is the caller's: pass
    :func:`rate_gate` into the field's tag-10 handler (``build._install_after_battle`` does)."""
    if scenes is None:
        scenes = (scene,) * 4
    eb = EbScript.from_bytes(eb_bytes)
    if slot is None:
        slot = eb.first_free_slot()
    out = edit.append_entry(eb_bytes, slot, _battle_entry(pattern, scenes, freq, gate))
    out = edit.activate(out, opcodes.init_code(slot, 0), spawn_wait_n=spawn_wait_n,
                        spawn_wait_occurrence=spawn_wait_occurrence)
    return out
