"""Inject an NPC into a field script, and move the player's spawn.

An NPC is built by cloning the field's player object (the entry that calls
``DefinePlayerCharacter``), neutralising it (NOP that opcode so it's an NPC, not a 2nd
player), repositioning it, optionally swapping its model + animations, and adding a
``_SpeakBTN`` (func tag 3) that opens a dialogue window. The clone is appended into a free
entry slot and spawned by overwriting a Main_Init ``Wait(2)`` filler with ``InitObject`` —
shift-free, so nothing else in the script moves.

Offsets are located **symbolically** (via the disassembler / byte patterns), not hardcoded,
so this works on any field whose player object follows the standard template — while
reproducing the proven hand-built results byte-for-byte.
"""

from __future__ import annotations

import struct

from ..binutils import pi16, pu8, pu16
from .. import _npcparams
from .._npcparams import NPC_PARAMS          # baked per-model NPC object params (animset/head-focus/size/clips)
from ..eb import EbScript, edit, opcodes
from ..eb.disasm import argsize, iter_code
from . import region as _region
from . import startup as _startup

# Character presets: (model, animset, {stand, walk, run, left, right} animation ids)
PRESETS = {
    "vivi": (8, 61, {"stand": 148, "walk": 571, "run": 419, "left": 917, "right": 918}),
    "zidane": (None, None, None),  # keep the cloned player's model/anims as-is
}
ANIM_ORDER = ("stand", "walk", "run", "left", "right")

DEFINE_PLAYER = 0x2C
SET_MODEL = 0x2F
SET_STAND_ANIM = 0x33
SET_HEAD_FOCUS_MASK = 0x8B

# The moogle field rigs (GEO_NPC_F0..F5_MOG). Re-skinning the cloned PLAYER template onto a moogle drags
# the template's head-focus mask (97,61 -- a human-rig value), which makes a moogle whip its WHOLE BODY to
# track the player ("head-follow goes crazy"). Real moogle NPCs use a head-ONLY mask (4,1) -- 50/50 in a
# 676-field census, incl. the real Stiltzkin (field 3100, Mognet Central). Normalize moogle re-skins to
# this source value (a same-length, byte-identical-to-source arg patch of the existing SetHeadFocusMask).
MOOGLE_MODELS = frozenset({220, 129, 196, 212, 198, 199})
MOOGLE_HEAD_FOCUS = (4, 1)               # moogle NPCs: head-only focus (50/50 census + the real Stiltzkin)

# ---- faithful NPC synthesis: emit a real standing-NPC object entry FROM SCRATCH (no player clone) --------
# The canonical real-NPC Init shape, byte-verified against Mognet Central (field 3100) standing moogles
# (Mosh / Mogliana) AND the real Stiltzkin: the four position consts -> SetModel -> CreateObject ->
# TurnInstant -> the five movement-anim setters -> SetObjectLogicalSize -> SetAnimationStandSpeed ->
# SetHeadFocusMask -> RETURN. NONE of the player rig's control cruft (DefinePlayerCharacter / EnableMove /
# EnableMenu / the animation-pack RunModelCode·RunSoundCode / SetTriangleFlagMask) leaks in. The Loop is the
# real 2-op standby (yield + jump-back). Per-model values beyond the confirmed moogle set fall back to safe
# defaults here; a baked model->object-params catalog (animset/head-focus/logical-size per model) is the
# planned fast-follow that makes EVERY model byte-faithful, not just moogles.
NPC_ENTRY_TYPE = 2                       # real NPC object entries are type 2 (so is the blank player entry)
DEFAULT_LOGICAL_SIZE = (14, 14, 22)      # collision box; the common real value (moogles + most humans)
MOOGLE_ANIMSET = 50                      # the moogle SetModel animset (real Mosh/Mogliana/Stiltzkin)
DEFAULT_ANIMSET = 50                     # phased fallback for an unknown model (refined by the per-model catalog)
# Head heights of models the per-model catalog leaves out: it holds GEO_NPC and GEO_MON rigs only. The engine hangs a
# speech window 4 * height + 50 units over the feet (ETb.GetMesPos). On a grown person (530) the moogle's 50 is the waist, so
# a party member placed as an NPC had his own window over his face. `_regen_npcparams` bakes the game's own height for every
# preset's model. Until it has been run on an install, the three by hand stand in: Zidane's and Steiner's are the game's
# (SetModel(98, 93) in field 250, SetModel(5489, 104) in 154 and 164 to 166); Freya's model is as tall as Steiner's.
HEAD_HEIGHTS = getattr(_npcparams, "HEAD_HEIGHTS", {98: 93, 5489: 104, 192: 104})
# (SelfMask, TargetMask), in the order SetHeadFocusMask (0x8B) reads them. THE PAIRING IS
# DIRECTIONAL: A turns its head toward B iff A.TargetMask & B.SelfMask != 0, at 31..2000u
# (EventEngine.ProcessNeck.CollisionNeck:127 -- the runtime test; DoEventCode NECKID:2042 sets the
# fields and raises actNeckT|actNeckM). ⚠ This constant's comment used to read "no automatic
# head-track (static facing)" and that was WRONG on the looking half: SelfMask 0 only means nobody
# turns toward THIS npc; TargetMask 65 shares bit 0 and bit 6 with the player template's SelfMask
# 97, so the npc DOES turn its head to watch the player. Head focus never moves the BODY -- that
# needs FollowFocus (0x91), which the kit does not emit -- so it cannot override `[[npc]] face`
# (in-game confirmed on bench 30900: six authored facings held with the player inside neck range).
DEFAULT_HEAD_FOCUS = (0, 65)             # non-moogle default: unfocusable BY others, still watches the player
STAND_SPEED = bytes([0x86, 0x00, 0x0E, 0x10, 0x12, 0x14])    # SetAnimationStandSpeed(14,16,18,20) -- invariant
NPC_STANDBY_LOOP = bytes([0x22, 0x00, 0x01, 0x01, 0xFA, 0xFF])   # yield(1) + JMP -6: the real standby loop
_CREATE_OBJECT = bytes([0x1D, 0x03, 0xD9, 0x00, 0x7F, 0xD9, 0x04, 0x7F])   # CreateObject(D9(0), D9(4))
_TURN_INSTANT = bytes([0x36, 0x01, 0xD9, 0x06, 0x7F])        # TurnInstant(D9(6))
_ANIM_OPS = (0x33, 0x34, 0x35, 0x7A, 0x7B)                   # stand, walk, run, left, right (ANIM_ORDER)


def _d9_const(idx: int, val: int) -> bytes:
    """``SetVar D9(idx) = val`` in the engine's own expression form: 05 D9 idx 7D <i16 LE> 2C 7F."""
    return bytes([0x05, 0xD9, idx, 0x7D]) + struct.pack("<h", int(val)) + bytes([0x2C, 0x7F])


def _anim16(anim_id, slot: str = "anim") -> int:
    """Validate a field anim id fits the 16-bit slot. The .eb anim-setter args are u16 AND the engine's
    Actor.idle/walk/run/turnl/turnr are UInt16 -- an oversized id would silently truncate (key % 65536),
    the engine would look up a key nobody registered, and NO clip would attach (frozen NPC + the
    head-focus spin artifact). Field-playable custom keys are minted at 60000-65535 by model-anim-new."""
    a = int(anim_id)
    if not 0 <= a <= 0xFFFF:
        raise ValueError(f"{slot} animation id {a} does not fit a field anim slot (16-bit, max 65535); "
                         f"field-playable custom keys are minted at 60000-65535 by model-anim-new")
    return a


def _anim_op(op: int, anim_id: int) -> bytes:
    """A movement-animation setter: <op> 00 <anim id, u16 LE>."""
    return bytes([op, 0x00]) + struct.pack("<H", _anim16(anim_id))


def _complete_anims(model, anims) -> dict:
    """A full ``{stand, walk, run, left, right}`` clip set -- the from-scratch Init has no cloned clip to keep,
    so every slot must be filled. Uses the given ``anims``, else the Info Hub model->gesture join; a missing
    slot falls back to ``stand``. Raises if the model resolves no animations at all (specify ``anims=``)."""
    a = dict(anims or {})
    if not a:
        from .. import catalog as _catalog
        a = dict(_catalog.npc_anims(int(model)) or {})
    if "stand" not in a or a.get("stand") is None:
        raise ValueError(f"NPC model {model}: no animations resolved -- pass anims={{stand,walk,run,left,right}}")
    return {name: a.get(name) if a.get(name) is not None else a["stand"] for name in ANIM_ORDER}


def _npc_object_params(model, animset):
    """``(animset, head_focus, logical_size)`` for an NPC model. The baked per-model catalog
    (:data:`ff9mapkit._npcparams.NPC_PARAMS`, the real values 156 NPC/creature rigs use) is authoritative;
    an explicit ``animset`` still wins. Off-catalog models fall back to the confirmed moogle set / safe
    defaults, the head height to :data:`HEAD_HEIGHTS` first."""
    p = NPC_PARAMS.get(int(model))
    if p:
        av = int(animset) if animset is not None else p["animset"]
        return av, p["head_focus"], p["logical_size"]
    is_moog = int(model) in MOOGLE_MODELS
    av = int(animset) if animset is not None else (MOOGLE_ANIMSET if is_moog else HEAD_HEIGHTS.get(int(model), DEFAULT_ANIMSET))
    hf = MOOGLE_HEAD_FOCUS if is_moog else DEFAULT_HEAD_FOCUS
    return av, hf, DEFAULT_LOGICAL_SIZE


def build_npc_init(*, model, animset, anims, x: int, z: int, facing: int = 0, y: int = 0,
                   head_focus=DEFAULT_HEAD_FOCUS, logical_size=DEFAULT_LOGICAL_SIZE,
                   init_tail: bytes = b"", shadow: bytes = b"") -> bytes:
    """Emit a faithful standing-NPC Init (func tag 0) from scratch -- the real-NPC opcode shape, NO player
    clone. ``anims`` must hold all five movement clips (see :func:`_complete_anims`). ``init_tail``
    (the prop recipe: EnableHeadFocus(0) / AttachObject ...) is spliced just before the RETURN, applying to
    the freshly created object. ``shadow`` (:func:`ff9mapkit.content.shadow.init_ops`) goes LAST, straight
    into the RETURN -- where stock sets an object's shadow (field 576: ``81 00 05 05 04``); ``b""`` (the
    default) keeps the Init byte-identical.

    ⚠ The Init is UNCONDITIONAL by law: a story/scenario gate must wrap the ``InitObject`` CALL SITE
    (``inject_npc`` composes it via ``region.guarded_call``), never return early from here -- an Init that
    returns before ``SetModel`` loads the object permanently HIDDEN (the OBJECT-INIT GATE LAW on
    :func:`ff9mapkit.content.region.guarded_call`)."""
    parts = []
    parts.append(_d9_const(0, x))
    parts.append(_d9_const(4, z))
    parts.append(_d9_const(6, facing))
    parts.append(_d9_const(2, y))
    parts.append(bytes([0x2F, 0x00]) + pu16(int(model)) + pu8(int(animset)))   # strict: a masked
    # model id is a DIFFERENT, plausible model loading silently instead of an error
    parts.append(_CREATE_OBJECT)
    parts.append(_TURN_INSTANT)
    for op, name in zip(_ANIM_OPS, ANIM_ORDER):
        parts.append(_anim_op(op, anims[name]))
    parts.append(bytes([0x4B, 0x00, logical_size[0] & 0xFF, logical_size[1] & 0xFF, logical_size[2] & 0xFF]))
    parts.append(STAND_SPEED)
    parts.append(bytes([0x8B, 0x00, head_focus[0] & 0xFF, head_focus[1] & 0xFF]))
    parts.append(bytes(init_tail))
    parts.append(bytes(shadow))
    parts.append(opcodes.RETURN)         # 0x04 -- the real NPC Init terminator
    return b"".join(parts)


def _find_player_entry(eb: EbScript) -> int:
    for e in eb.entries:
        if e.empty:
            continue
        f0 = e.func_by_tag(0)
        if f0 and any(ins.op == DEFINE_PLAYER for ins in eb.instrs(f0)):
            return e.index
    raise ValueError("no player object (DefinePlayerCharacter) found in any entry")


def _func0_locations(eb: EbScript, entry):
    """Return offsets (relative to func0 body start) of the opcodes we patch."""
    f0 = entry.func_by_tag(0)
    base = f0.abs_start
    loc = {"dpc": None, "model": None, "animset": None, "stand": None, "headfocus": None}
    for ins in iter_code(eb.data, f0.abs_start, f0.abs_end):
        if ins.op == DEFINE_PLAYER and loc["dpc"] is None:
            loc["dpc"] = ins.off - base
        elif ins.op == SET_MODEL and loc["model"] is None:
            # SetModel: op, argFlag, model(2), animset(1) -> model@+2, animset@+4
            loc["model"] = ins.off - base + 2
            loc["animset"] = ins.off - base + 4
        elif ins.op == SET_STAND_ANIM and loc["stand"] is None:
            loc["stand"] = ins.off - base + 2   # first anim-setter arg; 4 more follow every 4 bytes
        elif ins.op == SET_HEAD_FOCUS_MASK and loc["headfocus"] is None:
            loc["headfocus"] = ins.off - base + 2   # SetHeadFocusMask: op, flag, arg0, arg1 -> args@+2
    return f0, base, loc


def _find_var_const(body: bytes, var_index: int) -> int:
    """Offset (within body) of the 2-byte const a ``SetVar D9(var_index) = const`` assigns.

    Pattern: 05 D9 <var_index> 7D <lo> <hi> 2C 7F -> the const is the 2 bytes after 0x7D.
    """
    pat = bytes([0x05, 0xD9, var_index, 0x7D])
    i = body.find(pat)
    if i < 0:
        raise ValueError(f"no SetVar D9({var_index}) const found")
    return i + len(pat)


def _player_rig(data) -> tuple:
    """The field player's ``(model, animset, anims)`` -- the default rig for an NPC injected with NO model
    (preserves the pre-template default: a bare ``[[npc]]`` mirrored the field's current player avatar).
    Sourced as a clean model id + clip set read straight from the player Init, NOT a rig clone."""
    eb = EbScript.from_bytes(data)
    entry = eb.entry(_find_player_entry(eb))
    f0, base, loc = _func0_locations(eb, entry)
    if loc["model"] is None:
        raise ValueError("field player has no SetModel -- specify a model for the NPC")
    b = f0.abs_start
    model = int.from_bytes(data[b + loc["model"]:b + loc["model"] + 2], "little")
    animset = data[b + loc["animset"]] if loc["animset"] is not None else None
    anims = None
    if loc["stand"] is not None:
        anims = {name: int.from_bytes(data[b + loc["stand"] + 4 * k:b + loc["stand"] + 4 * k + 2], "little")
                 for k, name in enumerate(ANIM_ORDER)}
    return model, animset, anims


def inject_npc(data, x: int, z: int, *, facing: int = 0, preset: str | None = None, model=None,
               animset=None, anims=None, talk_text_id: int = 62, slot: int | None = None,
               spawn_wait_n: int = 2, spawn_wait_occurrence: int = 0,
               gate_flag: int | None = None, gate_require_set: bool = True,
               appears_scenario_min: int | None = None, appears_scenario_max: int | None = None,
               intro: bytes | None = None, speak_body: bytes | None = None,
               init_tail: bytes | None = None, bare: bool = False,
               reserve_party_band: bool = False, logical_size=None,
               boot_spawn: bool = True, talk_window: int = 1, talk_flags: int = 128,
               talk_dim=False, talk_dim_tint=None,
               talk_lock: bool = True, talk_lock_menu: bool = False, shadow=None,
               mcf: bool = False, talk_preempt: bytes = b"") -> bytes:
    """Inject an NPC at world (x, z), standing turned to ``facing``. Returns new .eb bytes.

    ``shadow`` casts the stock blob shadow (:mod:`ff9mapkit.content.shadow`) -- the ``[[npc]] shadow``
    value, sized for the NPC's FINAL model (after the player-rig default below). ``None`` (the default)
    emits nothing, so every caller that does not pass it builds byte-identically; the synthesize path passes
    it on a field without MapConfigData (a real field's MCF shadows its actors on its own). With ``mcf`` (the
    field ships MapConfigData) the only op is stock's ``DisableShadow`` for a ``shadow`` of False
    (:func:`ff9mapkit.content.shadow.mcf_ops`); anything else leaves the MCF's own shadow.

    ``facing`` is the raw FF9 compass byte (0=south/toward the camera, 64=west, 128=north, 192=east) --
    the ``[[npc]] face`` key. It rides the object's OWN ``SetVar D9(6)`` const, which the real-NPC Init's
    ``TurnInstant(D9(6))`` consumes right after ``CreateObject`` (:func:`build_npc_init`), so the NPC is
    already turned on frame 0 -- no spawn-facing flash, and no extra opcode over the default. The default
    0 reproduces every pre-existing build byte-for-byte. (A ``[[prop]]`` sets its facing through a SECOND
    ``TurnInstant`` in ``init_tail`` instead -- :func:`ff9mapkit.content.prop.prop_init_tail`, byte-matched
    to the shipping prop objects; leave that path alone.)

    ``reserve_party_band`` (the VERBATIM-fork path): a real field packs its NPC slots and reserves the
    LAST 9 entry slots for the playable characters (addressed positionally by the engine), so the kit's
    ``first_free_slot`` would seat the NPC inside that band = the engine reads it as a character. With this
    set, the NPC is inserted BELOW the band instead (the 9 character slots shift up one, every reference to
    them remapped +1 -- :func:`ff9mapkit.content.object.insert_entry_before_band`). Leave False on the
    synthesize path (a blank field has free NPC slots; behaviour is byte-identical to before).

    ``gate_flag`` (a GlobBool index) makes the NPC conditional -- absent (never created, never
    interactable) unless the flag is in the required state (``gate_require_set`` True = appears when
    the flag is SET, False = when CLEAR); ``appears_scenario_min``/``max`` gate on a ScenarioCounter
    beat window the same way. Both compile to a CALL-SITE guard around the ``InitObject`` in
    Main_Init (``region.guarded_call``) -- the way real fields story-gate objects. NEVER a gate inside
    the object's Init: an Init that returns before ``SetModel`` loads the object permanently HIDDEN
    when the gate passes (the OBJECT-INIT GATE LAW; the invisible-innkeeper bisect, in-game proven
    2026-07-12).

    ``intro`` (bytes) is a raw choreography block PREPENDED to this NPC's loop (tag 1), running in the
    NPC's own object context (``gExec`` == this NPC). A low-level splice hook -- the cutscene system no
    longer uses it (a cast scene runs through the conductor); it remains for bespoke injections. The
    block must be loop-safe: gated (a loop runs every frame) and never RETURN (it would kill the loop).

    ``speak_body`` (bytes) replaces the default ``_SpeakBTN`` (tag 3) -- pass a dialogue-choice body
    (:func:`ff9mapkit.content.choice.speak_body`) for a talk-to-branch NPC. Must end with a RETURN.

    ``talk_preempt`` (bytes) runs at the HEAD of the talk function, before whatever talk body follows -- the
    talk-started scene's arm (:func:`ff9mapkit.content.conductor.talk_preempt`: lock + raise GO and RETURN while
    a scene waits, else fall through). Empty = byte-identical."""
    if preset is not None:
        model, animset, anims = PRESETS[preset]
    if model is None:
        # no model/preset/archetype -> mirror the field's current player avatar (the pre-template default:
        # a bare [[npc]] / preset "zidane" looked like the player). Clean model+clips, not a rig clone.
        pmodel, pset, panims = _player_rig(data)
        model = pmodel
        animset = animset if animset is not None else pset
        anims = anims or panims
    anims = _complete_anims(model, anims)
    animset_v, head_focus, params_size = _npc_object_params(model, animset)
    # an explicit logical_size overrides the per-model catalog value -- the save-act props ship the
    # donor's own (1, 1, 1) collision box (an ACC accessory, not a character rig)
    ls = tuple(logical_size) if logical_size is not None else params_size

    # Init (tag 0): the real-NPC object shape, emitted FROM SCRATCH -- no player clone, no control cruft,
    # UNCONDITIONAL (the OBJECT-INIT GATE LAW). Story/beat gating wraps the InitObject call site below.
    shadow_ops = b""
    if shadow is not None:
        from . import shadow as _shadow
        shadow_ops = _shadow.mcf_ops(shadow) if mcf else _shadow.init_ops(model, shadow)
    body0 = build_npc_init(model=model, animset=animset_v, anims=anims, x=x, z=z, facing=int(facing),
                           head_focus=head_focus, logical_size=ls,
                           init_tail=bytes(init_tail or b""), shadow=shadow_ops)
    # Loop (tag 1): the real 2-op standby. An ACTOR cutscene's `intro` choreography PREPENDS here (NOT the
    # Init): the engine only advances animation frames at loop state 1, so a cutscene baked into the Init
    # (state 2) would glide FROZEN. It self-gates to run once per visit.
    body1 = (bytes(intro) + NPC_STANDBY_LOOP) if intro else NPC_STANDBY_LOOP

    eb = EbScript.from_bytes(data)
    # assemble the entry. A BARE object is Init-only (1 func, tag 0) -- the shipping set-dressing shape; it
    # has NO tag-3 talk func, so the engine's IsActuallyTalkable short-circuits on GetIP(...,3)==nil instead
    # of indexing past a too-short func (no per-frame IndexOutOfRange when the player stands near a prop). A
    # normal NPC keeps Init + Loop + _SpeakBTN (tag 3) so it can be talked to.
    if bare:
        table = struct.pack("<HH", 0, 1 * 4)
        entry_bytes = bytes([NPC_ENTRY_TYPE, 1]) + table + body0
    else:
        # talk_window/talk_flags/talk_dim: the [[npc]] `window`/`style`/`dim` keys (default 1/128,
        # no dim = the classic dialogue bubble; MES from the NPC's own tag-3 attributes the window
        # to the NPC itself; dim = the letter-reading fade bracket around the talk window).
        # talk_lock (default True): the ENGINE HAS NO DIALOG LOCK -- a WindowSync only blocks this
        # NPC's own thread, and the player walks freely under the open window unless the talk body
        # locks. Stock locks on 1,108/1,108 window-bearing talk handlers (100.0%, the movement
        # census -- studies/movement/SURVEY.md), so the bracket is the faithful default; lock=false
        # is the deliberate opt-out. (The old "the talk already halts the player" belief was
        # falsified by that census.)
        if speak_body is not None:
            f2 = speak_body
        else:
            from . import event as _event
            win = _event.message(talk_text_id, window=int(talk_window), flags=int(talk_flags),
                                 dim=talk_dim, dim_tint=talk_dim_tint)
            if talk_lock:
                win = _event.lock_bracket(win, menu=talk_lock_menu)
            f2 = win + opcodes.RETURN
        # IsActuallyTalkable (the per-frame talk-icon poll) blindly reads tag3[ip+7]/[ip+8]; a talk func
        # shorter than 9 bytes indexes PAST the entry buffer -> an IndexOutOfRange every frame the player is
        # near. Real talk funcs are 100+ bytes; pad ours to >= 9 (dead bytes after RETURN -> behaviour same).
        f2 = bytes(talk_preempt) + bytes(f2)
        if len(f2) < 9:
            f2 = bytes(f2) + b"\x00" * (9 - len(f2))
        table_len = 3 * 4
        nf0, nf1, nf2 = table_len, table_len + len(body0), table_len + len(body0) + len(body1)
        table = struct.pack("<HH", 0, nf0) + struct.pack("<HH", 1, nf1) + struct.pack("<HH", 3, nf2)
        entry_bytes = bytes([NPC_ENTRY_TYPE, 3]) + table + body0 + bytes(body1) + f2

    # 7) seat + spawn (shift-free): overwrite a Main_Init Wait(n) with InitObject(slot,0). On a verbatim
    # fork (reserve_party_band) seat_entry inserts the NPC BELOW the reserved party-character band instead of
    # into a blank free slot (which on a real field is an unused CHARACTER slot the engine would mis-read).
    # A story-gated NPC activates through a call-site GUARD block instead (the stock idiom; the guard bytes
    # can't fit a Wait filler, so it takes the fpos-fixing insert path).
    from . import object as _object
    out, slot = _object.seat_entry(data, entry_bytes, reserve_party_band=reserve_party_band, slot=slot)
    if not boot_spawn:
        # a POOLED behavior unit: the entry is seated DORMANT — no InitObject call site
        # at all (not even a guarded one); the behavior ticker's activation block
        # InitObjects it at runtime (the fort-condor rung-3 recipe, in-game proven).
        return out
    guards = list(_startup.scenario_window_conds(appears_scenario_min, appears_scenario_max))
    if gate_flag is not None:
        guards.append((_region.cond_truthy(_region.GLOB_BOOL, int(gate_flag)), bool(gate_require_set)))
    if guards:
        out = edit.activate_block(out, _region.guarded_call(guards, opcodes.init_object(slot, 0)))
    else:
        out = edit.activate(out, opcodes.init_object(slot, 0), spawn_wait_n=spawn_wait_n,
                            spawn_wait_occurrence=spawn_wait_occurrence)
    return out


def set_player_spawn(data, x: int, z: int, *, entry_index: int | None = None) -> bytes:
    """Move the player's spawn position (the SetVar D9(0)/D9(4) consts in its Init func)."""
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    f0 = eb.entry(pe).func_by_tag(0)
    body = bytearray(data[f0.abs_start:f0.abs_end])
    xo, zo = _find_var_const(body, 0), _find_var_const(body, 4)
    abs_x = f0.abs_start + xo
    abs_z = f0.abs_start + zo
    return edit.patch_bytes(edit.patch_bytes(data, abs_x, pi16(x)), abs_z, pi16(z))


def set_player_facing(data, face: int, *, entry_index: int | None = None) -> bytes:
    """Set the player's spawn FACING -- the SetVar D9(6) const in its Init, which the template's own
    ``TurnInstant(D9(6))`` consumes right after ``CreateObject``. A pure const patch (the same mechanism
    as :func:`set_player_spawn`; NPCs have always had this via ``build_npc_init(facing=)`` -- the player
    just never exposed it). ``face`` is the ``[[npc]]``/chest compass byte: 0=south, 64=west, 128=north,
    192=east."""
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    f0 = eb.entry(pe).func_by_tag(0)
    body = bytearray(data[f0.abs_start:f0.abs_end])
    return edit.patch_bytes(data, f0.abs_start + _find_var_const(body, 6), pi16(int(face)))


def inject_player_arrivals(data, arrivals, *, entry_index: int | None = None) -> bytes:
    """Compile a per-ENTRANCE arrival table into the player Init -- the destination-side half of the
    entrance contract every kit warp already writes (a gateway/choice/ladder exit sets ``D8:2 = entrance``
    then ``Field()``). Real fields dispatch on ``D8:2`` in the player Init to one ``D9(0)/D9(4)/D9(6)``
    (x/z/face) const block per door (Alexandria 100 has 4; the blank template keeps the bare ``D8:2`` read
    plus ONE default block). This inserts, at the END of that default const run -- so an unmatched
    entrance keeps ``[player] spawn`` -- one

        if (D8:2 == entrance) { D9(0)=x ; D9(4)=z ; [D9(6)=face] }

    per row (field 706's conditional form, the proven :func:`ff9mapkit.content.ladder.inject_reentry_spawn`
    splice), BEFORE ``CreateObject(D9(0),D9(4))``/``TurnInstant(D9(6))`` consume the vars: placement is
    pre-creation, frame 0, no base-spawn flash. ``arrivals`` = ``[{entrance, pos: [x, z], face?}, ...]``.
    The result round-trips through ``eventscan.scan_player_arrivals`` (the decoder is the offline oracle)."""
    rows = [(int(a["entrance"]), int(a["pos"][0]), int(a["pos"][1]),
             None if a.get("face") is None else int(a["face"])) for a in arrivals]
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    init = eb.entry(pe).func_by_tag(0)
    if init is None:
        raise ValueError("player entry has no Init (tag 0)")
    rel = None
    for ins in eb.instrs(init):                       # anchor: the LEADING [bare D8:2 read +] D9-const run
        raw = data[ins.off:ins.end]
        if ins.op == 0x05 and len(raw) == 8 and raw[1] == 0xD9 and raw[3] == 0x7D and raw[6] == 0x2C:
            rel = ins.end - init.abs_start            # ...ends after the last default spawn const
            continue
        if ins.op == 0x05 and len(raw) == 4 and raw[1] == 0xD8 and raw[2] == 0x02 and rel is None:
            continue                                  # the template's own entrance read heads the run
        break
    if rel is None:
        raise ValueError("player Init has no leading SetVar D9 spawn-const run; cannot add arrivals")
    blob = b"".join(
        _region.if_block(
            _region.cond_eq(_region.GLOB_INT16, _region.FIELD_ENTRANCE_IDX, ent),
            _region.set_var(_region.MAP_INT16, 0, x)
            + _region.set_var(_region.MAP_INT16, 4, z)
            + (b"" if face is None else _region.set_var(_region.MAP_INT16, 6, face)))
        for ent, x, z, face in rows)
    return edit.insert_in_function(data, pe, 0, rel, blob)


def set_player_model(data, model_id: int, anims: dict | None = None, *,
                     animset: int | None = None, entry_index: int | None = None) -> bytes:
    """Re-skin the PLAYER's field avatar to ``model_id`` + its movement ``anims`` -- the `[player] model=`
    option (walk an authored field as a Moogle / any model, the World-Hub PC). Patches the player entry's
    Init ``SetModel`` + the 5 movement-animation setters in place (same byte-exact width as a swap), while
    KEEPING ``DefinePlayerCharacter`` (it is still the player, just a different rig). This is the field-side
    twin of ``playerswap.swap_player`` for a SYNTHESIZED field (vs a fork): the player here is the blank
    field's Zidane, found unambiguously by :func:`_find_player_entry`.

    ``anims`` = ``{stand, walk, run, left, right}`` (from :func:`ff9mapkit.catalog.npc_anims`); a missing key
    keeps the cloned clip. Only MOVEMENT clips are swapped -- a scripted-gesture cutscene would still play
    the donor rig's gesture clips (same caveat as ``--swap-player``); a hub field is free-roam, so clean.
    Raises if the player Init has no ``SetModel`` to re-skin."""
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    entry = eb.entry(pe)
    f0, _base0, loc = _func0_locations(eb, entry)
    if loc["model"] is None:
        raise ValueError("player Init has no SetModel -- cannot set [player] model")
    body0 = bytearray(data[f0.abs_start:f0.abs_end])
    body0[loc["model"]:loc["model"] + 2] = pu16(int(model_id))
    if animset is not None and loc["animset"] is not None:
        if not 0 <= int(animset) <= 0xFF:             # a 1-byte field: mask it and a bad id becomes a
            raise ValueError(f"[player] animset {animset} does not fit u8 (0-255)")   # plausible one
        body0[loc["animset"]] = int(animset)
    if anims and loc["stand"] is not None:
        for k, name in enumerate(ANIM_ORDER):
            if name in anims and anims[name] is not None:
                o = loc["stand"] + 4 * k
                body0[o:o + 2] = pu16(_anim16(anims[name], slot=name))
    # moogle PC head-focus: a moogle avatar inherits the template's human head mask (97,61) -> a spin-to-
    # face when idle near an NPC. Match the real moogle value (4,1); only for moogle rigs (a human [player]
    # model= keeps its own mask). Same length -> stays in the in-place patch.
    if int(model_id) in MOOGLE_MODELS and loc["headfocus"] is not None:
        body0[loc["headfocus"]:loc["headfocus"] + 2] = bytes(MOOGLE_HEAD_FOCUS)
    return edit.patch_bytes(data, f0.abs_start, bytes(body0))   # same length -> in-place


# THE FOOTSTEP REGISTRATIONS: RunModelCode(code, clip, frame, sound) on the player (op 0x88 -> fldchar.cs:122-150).
# code 16 sets the sound a footfall plays on an ordinary triangle, 17 the one it plays on an ALTERNATE-footstep
# triangle (triFlags 0x1000, FF9Snd.cs:1356-1360), 18 its random pitch, 19 deletes the record; (clip, frame) is the
# footfall -- the template's Zidane steps on walk clip 25 frames 4 / 13 and run clip 38 frames 0 / 8. The template
# registers 912 for BOTH codes, so an alternate-footstep surface sounds exactly like the floor until code 17 differs
# (stock's common pairs: 912/907, 912/914, 914/923). The engine wipes these records on every field load, battle
# return included (FF9StateFieldMap.ff9ResetStateFieldMap), which is why stock's Main_Reinit re-runs them.
FOOTSTEP_CODE_NORMAL = 16
FOOTSTEP_CODE_ALT = 17
FOOTSTEP_CODES = (16, 17, 18)


def player_footsteps(data, *, entry_index: int | None = None) -> list:
    """The player Init's footstep registrations: ``[(code, clip, frame, sound), ...]`` for each literal
    ``RunModelCode`` 16/17/18, in order (empty when the player has none)."""
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    f0 = eb.entry(pe).func_by_tag(0)
    if f0 is None:
        return []
    return [tuple(int(a) for a in ins.args) for ins in eb.instrs(f0)
            if ins.op == 0x88 and len(ins.args) == 4 and not any(ins.arg_is_expr) and int(ins.args[0]) in FOOTSTEP_CODES]


def set_player_footsteps(data, *, normal: int | None = None, alt: int | None = None,
                         entry_index: int | None = None) -> bytes:
    """The ``[player] footstep`` / ``footstep_alt`` options: set the SOUND of every footstep registration in the
    player Init -- ``normal`` on each code-16 row (an ordinary triangle), ``alt`` on each code-17 row (an
    alternate-footstep triangle, ``[[surface]] footstep = "alt"``). An in-place same-width patch of the literal
    operand. Raises ValueError when the player Init registers no footstep of that kind, or for a sound id outside
    0-65535."""
    from .object import _arg_byte_offset
    want = {FOOTSTEP_CODE_NORMAL: normal, FOOTSTEP_CODE_ALT: alt}
    for code, snd in want.items():
        if snd is not None and not (isinstance(snd, int) and not isinstance(snd, bool) and 0 <= snd <= 0xFFFF):
            raise ValueError(f"[player] {'footstep' if code == 16 else 'footstep_alt'} = {snd!r}: a sound id 0-65535 "
                             f"(`ff9mapkit sfx-list`)")
    eb = EbScript.from_bytes(data)
    pe = entry_index if entry_index is not None else _find_player_entry(eb)
    f0 = eb.entry(pe).func_by_tag(0)
    if f0 is None:
        raise ValueError("the player entry has no Init -- cannot set its footstep sounds")
    body = bytearray(data[f0.abs_start:f0.abs_end])
    hit = {16: 0, 17: 0}
    for ins in eb.instrs(f0):
        if ins.op != 0x88 or len(ins.args) != 4 or any(ins.arg_is_expr):
            continue
        code = int(ins.args[0])
        if code not in want or want[code] is None:
            continue
        bo = _arg_byte_offset(ins, 3)
        width = argsize(0x88, 3)
        if bo is None or width != 2:
            continue
        o = ins.off - f0.abs_start + bo
        body[o:o + 2] = pu16(int(want[code]))
        hit[code] += 1
    for code, snd in want.items():
        if snd is not None and not hit[code]:
            raise ValueError(f"the player Init registers no code-{code} footstep, so [player] "
                             f"{'footstep' if code == 16 else 'footstep_alt'} has nothing to set")
    return edit.patch_bytes(data, f0.abs_start, bytes(body))


# RunSoundCode(4616, 912): a sound/voice-bank PRELOAD the blank player template carries from its SOURCE
# field. In a custom field that bank is never loaded, so the engine throws "Music Id 912 not found" each
# time the loop sound retries -> a per-frame KeyNotFoundException = lag (seen on the hut, field 4000). The
# model-pack RunModelCode ops alongside it do NOT throw (different subsystem), so they stay (the player
# still animates) -- we neutralise only the offending sound op.
PLAYER_STALE_SOUND = (0xC5, (4616, 912))   # (op, args) -- RunSoundCode(4616, 912)


def neutralize_player_audio_cruft(data) -> bytes:
    """Skip the stale ``RunSoundCode(4616, 912)`` preload ops in the PLAYER entry's Init (in-place, same
    length). Removes the per-frame 'Music Id 912' exception spam every synthesized field's player inherits
    from the blank template, without touching animation (the model-pack loads are kept). No-op if absent.

    Each op becomes a ``JMP`` over its own bytes (:func:`ff9mapkit.eb.edit.skip_range`), NOT a 0x00 fill.
    0x00 is a one-tick yield in the engine: the eight 6-byte ops zero-filled were 48 yields between
    ``SetModel`` and ``DefinePlayerCharacter``, so the player's controller existed ~1.6 s before it was the
    player. Field 2507's delayed walkmesh pass (``FieldMap.DelayedActiveTri``, 0.5 s in) detached it in that
    window (studies/fork-walkmesh-hotfix/FINDINGS.md). With the jumps the Init runs in one tick, as the real
    player's does."""
    op, want = PLAYER_STALE_SOUND
    eb = EbScript.from_bytes(data)
    try:
        f0 = eb.entry(_find_player_entry(eb)).func_by_tag(0)
    except ValueError:
        return data if isinstance(data, bytes) else bytes(data)
    if f0 is None:
        return data if isinstance(data, bytes) else bytes(data)
    out = bytes(data)
    instrs = list(eb.instrs(f0))
    for k, ins in enumerate(instrs):
        if ins.op == op and tuple(ins.args or ()) == want:
            end = instrs[k + 1].off if k + 1 < len(instrs) else f0.abs_end
            out = edit.skip_range(out, ins.off, end - ins.off)   # a JMP over the op: no event tick
    return out
