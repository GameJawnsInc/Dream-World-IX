"""Add the after-battle handler (entry-0 tag-10 "Main_Reinit") a custom field needs.

After a random battle, EventEngine restores the field then calls Request(entry0, 0, 10).
``EnterBattleEnd`` has suspended every object; only when the tag-10 handler RETURNS at level
0 does ``ExitBattleEnd`` un-suspend them. Battle fields ship a Main_Reinit; fields cloned
from a cutscene field (like our blank) have none, so the player stays frozen after battle.

The handler is RESTORE-NOT-GRANT (movement survey Tier-2 item 7, stock's own Reinit semantics):
``if (IsMovementEnabled && !MAP156) EnableMove``. The engine restores the PRE-BATTLE
``usercontrol`` via context-copy BEFORE requesting tag-10 (EventEngine.cs:668-669), so sysvar 2
here reads the pre-battle lock state -- the engine's restored context IS the latch, no script
flag bookkeeping needed (stock maintains GlobBool 158 for the same job). A battle that fired
inside a lock (a scripted / behavior-tree ``Battle`` -- random encounters cannot accumulate
while locked) returns still locked, and the interrupted bracket's own EnableMove restores
control when its scene finishes; the old unconditional grant freed the player mid-scene.
MAP-bool 156 (:data:`region.STAY_LOCKED_IDX`) is the one-way stay-locked latch. A free-roam
battle reads sysvar2==1 and 156==0, so the grant runs exactly as before. With ``with_fade=True``
the body is prefixed with a quick ``FadeFilter`` fade-in, because the battle-return fade is a
256-frame *timed* fade that only a field-issued FadeFilter overrides (Main_Init issues one, but
after battle the field runs tag-10, not Main_Init).

Re-layout: entry-0's function table grows by one 4-byte slot (existing funcs' fpos += 4); the
new function body is appended after entry-0's code; every later entry shifts in the file so
its entry-table offset += growth. entryCount is unchanged.
"""

from __future__ import annotations

from ..eb import edit, opcodes
from . import region as _region

REINIT_TAG = 10
FOOTSTEP_RESTORE_TAG = 11     # the player function that re-registers its footsteps (stock field 50's Zidane_11, HW export 1, is tag 11);
                              # clear of every kit player band (ladder 17+, forced ATE 38, jump 40+, platform 56+, ...)
PLAYER_UID = 250

# `if (IsMovementEnabled && !MAP156)` -- the restore-not-grant gate (module docstring): sysvar 2
# carries the engine-restored pre-battle lock state; MAP 156 is the one-way stay-locked latch.
GRANT_GATE = bytes([_region.EXPR_OP, _region.T_SYSVAR, _region.SYSVAR_USERCONTROL,
                    _region.MAP_BOOL, _region.STAY_LOCKED_IDX,
                    _region.T_NOT, _region.T_ANDAND, _region.T_END])


def add_reinit(eb_bytes, *, with_fade: bool = True, fade_frames: int = 16,
               tag: int = REINIT_TAG, prologue: bytes = b"", restore: bytes = b"") -> bytes:
    """Add an entry-0 tag-10 handler (``if (control was on && !stay-locked) EnableMove; return``),
    optionally with a fast fade-in. See the module docstring for the restore-not-grant gate.

    ``prologue`` (default empty) is raw bytecode run FIRST -- before the fade-in/EnableMove -- e.g. the
    ``[deathrules] on_defeat`` wipe-warp check (:func:`ff9mapkit.battle.deathrules.field_prologue`), which
    may ``Field()``-transition away so nothing after it runs on that path. ``restore`` runs next: what the
    battle's field reload wiped and the field still needs (:func:`add_footstep_restore`'s call).

    THE TRIANGLE MASK: the return from a battle builds the walkmesh state afresh, so the attribute mask
    SetTriangleFlagMask sets is 0 again -- every door strip open to everyone. The handler sets it as stock's
    Main_Reinit does: 127 at once (the player's 0x80 strips lifted, as for any scripted walk; NPC strips kept),
    255 together with the EnableMove grant."""
    body = bytes(prologue) + bytes(restore) + opcodes.set_triangle_flag_mask(127)
    if with_fade:
        body += opcodes.fade_filter(2, fade_frames, 0, 0, 0, 0)   # SUB => fade-IN over N frames
    body += _region.if_block(GRANT_GATE, opcodes.ENABLE_MOVE + opcodes.set_triangle_flag_mask(255)) + opcodes.RETURN
    # THE SPLICE is eb.edit.add_function's -- this function was its un-generalized original (the entry-0
    # case: grow the func table by one slot, existing fpos += 4, the body after the code, every later
    # entry relocated by the growth). Pure gain over the inline copy it replaces: an EMPTY entry 0 raises
    # here, where the copy silently returned a corrupt file.
    return edit.add_function(eb_bytes, 0, tag, body)


def add_footstep_restore(eb_bytes, *, tag: int = FOOTSTEP_RESTORE_TAG) -> tuple:
    """THE FOOTSTEP RESTORE: the engine wipes every footstep registration on each field load, the return from a
    battle included (HonoluluFieldMain.ff9InitStateFieldMap -> FF9StateFieldMap.ff9ResetStateFieldMap), and the
    player's Init -- where the template registers them -- does not run again after a battle. Stock's Main_Reinit
    re-runs the player's footstep function (``RunScriptAsync(0, 250, 11)``, field 50's Zidane_11). This adds the
    same: a player function ``tag`` holding a byte-for-byte copy of the player Init's literal footstep
    registrations (RunModelCode 16/17/18, after every [player] footstep patch), and returns
    ``(eb_bytes, call)`` -- ``call`` the bytes the tag-10 handler runs (``restore=``). A player with no
    registrations, or a tag already taken, returns ``(eb_bytes, b"")`` unchanged."""
    from ..eb import EbScript
    from .npc import FOOTSTEP_CODES, _find_player_entry
    eb = EbScript.from_bytes(eb_bytes)
    try:
        pe = _find_player_entry(eb)
    except ValueError:
        return eb_bytes, b""
    entry = eb.entry(pe)
    f0 = entry.func_by_tag(0)
    if f0 is None or entry.func_by_tag(tag) is not None:
        return eb_bytes, b""
    rows = b"".join(bytes(eb_bytes[ins.off:ins.end]) for ins in eb.instrs(f0)
                    if ins.op == 0x88 and len(ins.args) == 4 and not any(ins.arg_is_expr)
                    and int(ins.args[0]) in FOOTSTEP_CODES)
    if not rows:
        return eb_bytes, b""
    return (edit.add_function(eb_bytes, pe, tag, rows + opcodes.RETURN),
            opcodes.run_script_async(0, PLAYER_UID, tag))
