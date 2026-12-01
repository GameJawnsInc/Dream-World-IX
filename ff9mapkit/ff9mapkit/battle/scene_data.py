"""Tune a forked battle's gameplay (the BTL_SCENE ``dbfile0000.raw16``) from a battle.toml ``[scene]``.

A tier-c mint forks a donor battle's raw16 verbatim; this module SURGICALLY patches it with author
overrides -- enemy positions, stats, rewards, and the camera pose -- WITHOUT changing enemy TYPES (so the
forked raw17 attack sequences + the loaded enemy GEO/models stay valid). Only the edited fields change;
every other byte is verbatim, so we never risk mis-packing the 116-byte monster struct.

Layout (from Memoria ``BTL_SCENE.ReadBattleScene``):
  header 8B: Ver(1) PatCount(1) TypCount(1) AtkCount(1) Flags(2) pad(2)
  pattern i @ 8 + 56*i (56B): Rate(1) MonsterCount(1) Camera(1) Pad0(1) AP(u32) then 4x SB2_PUT(12B)
    SB2_PUT j @ +8 + 12*j: TypeNo(1) Flags(1) Pease(1) Pad(1) Xpos(i16) Ypos(i16) Zpos(i16) Rot(i16)
  monster t @ 8 + 56*PatCount + 116*t (116B, SB2_MON_PARM): the fields we edit are
    ResistStatus@0 AutoStatus@4 InitialStatus@8 (u32 BattleStatus masks)
    MaxHP@12(u16) MaxMP@14(u16) WinGil@16(u16) WinExp@18(u16) WinItems@20(4B) StealItems@24(4B)
    Element{Speed@52,Str@53,Mag@54,Spr@55} Null/Absorb/Half/Weak-Element@60/61/62/63(1B each)
    Level@64 Category@65 HitRate@66 Phys/Mag-Def+Evade@67-70 BlueMagic@71 WinCard@105
  pattern AP @ pattern+4 (u32) = the GAMEPLAY AP reward (the per-type AP@50 is unused for rewards).

A stat edit targets the slot's TYPE (SB2_MON_PARM is per type), so two slots sharing a type share stats
(a real FF9 constraint) -- the editor warns when a type is tuned twice. Element/status fields take a list of
NAMES (or a raw int); see :mod:`battlecsv` for the name<->bit tables and the [PatchableField] note.
"""
from __future__ import annotations

import struct

from .. import items
from . import battlecsv

_HDR = 8
_PAT = 56
_MON = 116
_PUT = 12
_FLG_TARGETABLE = 1     # SB2_PUT.FLG_TARGETABLE -- the enemy can be selected/attacked (FLG_MULTIPART=2)

# SB2_MON_PARM scalar field -> (offset, struct-fmt). Offsets RELATIVE to the 116-byte monster block; verified
# vs BTL_SCENE.cs:54-122 + the scene_codec round-trip. All raw17-safe (no model/type bytes).
_MON_FIELDS = {
    "hp": (12, "<H"), "mp": (14, "<H"), "gil": (16, "<H"), "exp": (18, "<H"),
    "speed": (52, "<B"), "strength": (53, "<B"), "magic": (54, "<B"), "spirit": (55, "<B"),
    "level": (64, "<B"), "category": (65, "<B"), "hit_rate": (66, "<B"),
    "phys_def": (67, "<B"), "phys_evade": (68, "<B"), "mag_def": (69, "<B"), "mag_evade": (70, "<B"),
    "blue_magic": (71, "<B"), "win_card": (105, "<B"),
}
_MON_INT_MAX = {"<H": 0xFFFF, "<B": 0xFF}

# Element-affinity bytes (a 1-byte EffectElement bitmask each) + status masks (a u32 BattleStatus each),
# RELATIVE to the monster block. The author value is a list of element/status NAMES (or a raw int) -- see
# battlecsv.encode_elements / encode_status. `null` = GuardElement (nullified/immune elements).
_MON_ELEM_FIELDS = {"null": 60, "absorb": 61, "half": 62, "weak": 63}
_MON_STATUS_FIELDS = {"resist_status": 0, "auto_status": 4, "initial_status": 8}

# Per-enemy MON flags (SB2_MON_PARM.Flags @48, u16 = ENEMY_INFO.flags) -- raw16-ONLY (not a [PatchableField], so
# BattlePatch can't reach it; this is the one enemy-identity gap the BP surface leaves). Named bits from
# ENEMY.cs:37-39: die_atk/die_dmg pick the death-animation path. non_dying_boss drives the engine's HP logic ONLY
# when the player's Memoria.ini has [Battle] CustomBattleFlagsMeaning = 1 (btl_para.cs Get/SetLogicalHP: the
# author gives the enemy a +10000 buffer in hp -- btl_init loads MaxHP raw -- the shown HP is raw-10000, and
# damage never takes raw HP below 1, so the AI ends the fight). Under the default 0 -- the live ini too -- the
# HP logic ignores the bit (enemy AI can still read/write it, SV_FunctionEnemy[109]) and floors HP at 1 only for
# its hard-coded NonDyingBossBattles set of STOCK scene ids, so a minted scene's flagged enemy still dies
# (apply_scene_edits warns). The author value is a list of NAMES or a raw int (the high bits are read by some
# enemies' AI .eb, so a raw int passes them through).
_MON_FLAGS_OFF = 48
_MON_FLAG_NAMES = {"die_atk": 1, "die_dmg": 2, "non_dying_boss": 4}
NON_DYING_BOSS_WARNING = (
    "slot {slot}: non_dying_boss only works when the player's Memoria.ini has [Battle] CustomBattleFlagsMeaning = 1 "
    "(default 0; it is install-wide and also changes what ability flags mean, so a mod cannot set it). Under the "
    "default the engine's HP logic ignores this bit and keeps HP at 1 only for its own list of stock boss "
    "scenes, so this enemy can still be killed. Stock's way: give the boss 10000 extra HP and end the fight from "
    "its AI when HP drops below 10000. With the setting on, the bit also expects that +10000 buffer (shown HP = "
    "HP - 10000).")

# [scene]-level Flags (the scene header @4, a u16) -- the ENCOUNTER RULES. Named bits from BTL_SCENE scene_flags
# (scene_codec: preemptive = SpecialStart bit0, back_attack bit1, no_exp bit3, can't-escape = Runaway bit5).
# Authoring a `[scene] flags` list CLEARS these 4 known bits then ORs the named ones (any OTHER header bit is
# preserved); a raw int REPLACES the whole word. Absent -> the donor's header flags are kept verbatim.
_SCENE_FLAGS_OFF = 4
_SCENE_FLAG_NAMES = {"preemptive": 0x01, "back_attack": 0x02, "no_exp": 0x08, "no_escape": 0x20}
_SCENE_FLAG_MASK = 0x01 | 0x02 | 0x08 | 0x20

# RE-SKIN: the (offset, length) byte ranges of the MODEL + display fields, copied VERBATIM from a real donor
# enemy so a forked enemy's BODY looks like a different creature while keeping its own gameplay. The appearance
# is a self-consistent group: Geo (the model), Mot[6] (six GLOBAL animation ids = the IDLE/DAMAGE/DEATH motions,
# `BattleUnit.cs:858-878`; the engine resolves them to THAT model's clips, `btl_init.cs:240`/`:521-522`, and a
# clip that doesn't belong to the loaded model FREEZES the battle), Mesh[2], Radius (-> radius_collision,
# `btl_init.cs:68`; model-size-attached -- the Geo table only sets radius_effect/height, so Radius@28 is LIVE,
# keep it), plus the model-ATTACHED cosmetics (bone[4], die/start SFX, status-icon bones + offsets, shadow
# bones + offsets). Swapping Geo alone leaves the OLD model's Mot ids -> wrong/missing clips, so a re-skin
# transplants the WHOLE block. The GAMEPLAY fields (status/hp/mp/rewards/stats/elements/level/category/defences/
# blue_magic/win_card) are deliberately OUTSIDE these ranges -- they stay the target's.
#
# SCOPE -- this is a BODY re-skin, NOT a full one (★ IN-GAME PROVEN 2026-06-13: a Goblin re-skinned to the Fang
# IDLED as a quadruped Fang but ATTACKED Goblin-like). The transplanted Mot[6] DO drive the new model's own idle/
# damage/death; but the per-ATTACK animation is bound by the donor scene's raw17 btlseq (keyed by Konran@78, the
# per-type AnmOfsList selector, `btlseq.cs:1150-1151`), which is KEPT -- so the ATTACK plays the TARGET's clip
# retargeted onto the new mesh (clip-path-by-name, `AnimationFactory.cs:60`, never crashes). DO NOT add Konran@78
# or MesCnt@79 (the message-count cursor) to these ranges -- both are raw17/text linkage tied to the TARGET scene.
# Flags@48 (incl. die_atk/die_dmg, which pick the death-anim path) also stays the target's -- it carries gameplay bits.
_RESKIN_RANGES = (
    (28, 20),    # Radius(2) Geo(2) Mot[6](12) Mesh[2](4)  -- the model + its 6 idle/damage/death anim ids
    (72, 6),     # Bone[4](4) DieSfx(2)
    (80, 18),    # IconBone[6] IconY[6] IconZ[6]           -- status-icon attach (bone indices are model-specific)
    (98, 6),     # StartSfx(2) ShadowX(2) ShadowZ(2)
    (104, 1),    # ShadowBone   (NOT WinCard@105 -- a reward)
    (106, 4),    # ShadowOfsX(2) ShadowOfsZ(2)
    (110, 1),    # ShadowBone2  (NOT Pad0@111)
)


# Named bits the fight ledger reads/ORs (ENEMY.cs:37-39, SB2_PUT.FLG_MULTIPART). The offsets stay owned here.
MON_FLAG_DIE_ATK = _MON_FLAG_NAMES["die_atk"]
MON_FLAG_NON_DYING_BOSS = _MON_FLAG_NAMES["non_dying_boss"]
PUT_FLAG_MULTIPART = 2


class SceneEditError(ValueError):
    pass


def mon_flags(raw16: bytes, type_no: int) -> int:
    """Enemy ``type_no``'s SB2_MON_PARM Flags word (u16 @48: die_atk / die_dmg / non_dying_boss ...)."""
    patcount, typcount, _atk = parse_counts(raw16)
    if not 0 <= type_no < typcount:
        raise SceneEditError(f"type {type_no} out of range (the scene has {typcount} type(s))")
    return struct.unpack_from("<H", raw16, _mon_base(patcount) + _MON * type_no + _MON_FLAGS_OFF)[0]


def with_mon_flags(raw16: bytes, type_no: int, word: int) -> bytes:
    """``raw16`` with enemy ``type_no``'s Flags word replaced by ``word`` (every other byte verbatim)."""
    patcount, typcount, _atk = parse_counts(raw16)
    if not 0 <= type_no < typcount:
        raise SceneEditError(f"type {type_no} out of range (the scene has {typcount} type(s))")
    if not 0 <= int(word) <= 0xFFFF:
        raise SceneEditError(f"flags word {word} out of range (0-65535)")
    b = bytearray(raw16)
    struct.pack_into("<H", b, _mon_base(patcount) + _MON * type_no + _MON_FLAGS_OFF, int(word))
    return bytes(b)


def slot_put(raw16: bytes, slot: int, pattern: int = 0) -> tuple:
    """``(TypeNo, Flags)`` of a pattern's SB2_PUT ``slot`` -- after ``monster_count`` every pattern holds the same
    composition, so pattern 0 is the fight."""
    patcount, _typ, _atk = parse_counts(raw16)
    if not 0 <= pattern < patcount or not 0 <= slot < 4:
        raise SceneEditError(f"no pattern {pattern} / slot {slot} in this scene")
    po = _HDR + _PAT * pattern + 8 + _PUT * slot
    return raw16[po], raw16[po + 1]


def parse_counts(raw16: bytes):
    """(PatCount, TypCount, AtkCount) from the header."""
    if len(raw16) < _HDR:
        raise SceneEditError("raw16 too short")
    return raw16[1], raw16[2], raw16[3]


def _mon_base(patcount: int) -> int:
    return _HDR + _PAT * patcount


def mon_block(raw16: bytes, type_no: int) -> bytes:
    """The verbatim 116-byte SB2_MON_PARM block for enemy ``type_no`` -- the SOURCE of a re-skin transplant
    (read from a real donor scene). Raises if ``type_no`` is out of range or the block is truncated."""
    patcount, typcount, _atk = parse_counts(raw16)
    if not 0 <= type_no < typcount:
        raise SceneEditError(f"donor type {type_no} out of range (the donor scene has {typcount} type(s))")
    base = _mon_base(patcount) + _MON * type_no
    if len(raw16) < base + _MON:
        raise SceneEditError("donor raw16 truncated -- can't read the monster block")
    return bytes(raw16[base:base + _MON])


def _apply_reskin_block(b: bytearray, mon_off: int, donor_block: bytes, slot=None) -> None:
    """Copy the :data:`_RESKIN_RANGES` (model + display fields) from a real donor's 116-byte monster block
    into the target type's block at ``mon_off`` -- the model swap. The gameplay fields are left untouched."""
    if len(donor_block) != _MON:
        where = f"slot {slot}: " if slot is not None else ""
        raise SceneEditError(f"{where}re-skin donor block is {len(donor_block)} bytes, expected {_MON}")
    for off, ln in _RESKIN_RANGES:
        b[mon_off + off:mon_off + off + ln] = donor_block[off:off + ln]


def apply_scene_edits(raw16: bytes, scene: dict) -> tuple[bytes, list[str]]:
    """Patch ``raw16`` with a battle.toml ``[scene]`` dict. Returns (patched_bytes, warnings).

    SPAWN COMPOSITION (``monster_count`` set) re-composes a DETERMINISTIC fight: it writes the SAME
    composition (count + per-slot type/placement) to EVERY pattern, so whichever pattern the engine rolls
    yields the user's fight -- and ``build.py`` re-authors the battle eb's Main_Init to match (one enemy-AI
    object per slot), which is what lets a mint exceed the donor's natural enemy count (up to the engine's
    hard cap of 4) using the scene's existing types. Without ``monster_count`` it only TUNES the one
    ``pattern`` (positions/stats/rewards/camera), leaving the composition + the eb untouched.
    """
    patcount, typcount, _atk = parse_counts(raw16)
    b = bytearray(raw16)
    warnings: list[str] = []
    enemies = scene.get("enemy", [])

    if "flags" in scene:                                    # [scene] ENCOUNTER RULES -> the header Flags u16
        cur = struct.unpack_from("<H", b, _SCENE_FLAGS_OFF)[0]
        struct.pack_into("<H", b, _SCENE_FLAGS_OFF, _encode_scene_flags(scene["flags"], cur))

    cam = None
    if "camera" in scene:
        cam = int(scene["camera"])
        if not 0 <= cam <= 255:
            raise SceneEditError(f"[scene] camera {cam} out of range (0-2 = a fixed PSX pose, >=3 random)")
    mc = None
    if "monster_count" in scene:
        mc = int(scene["monster_count"])
        if not 1 <= mc <= 4:
            raise SceneEditError(f"[scene] monster_count {mc} out of range (1-4; engine hard cap)")
    ap = None
    if "ap" in scene:
        ap = int(scene["ap"])
        if not 0 <= ap <= 0xFFFFFFFF:
            raise SceneEditError(f"[scene] ap {ap} out of range (0-{0xFFFFFFFF})")

    # spawn composition -> apply to ALL patterns (uniform/deterministic); else tune the one selected pattern
    if mc is not None:
        pats = list(range(patcount))
    else:
        p = int(scene.get("pattern", 0))
        if not 0 <= p < patcount:
            raise SceneEditError(f"[scene] pattern {p} out of range (this scene has {patcount} pattern(s))")
        pats = [p]

    mon_base = _mon_base(patcount)
    for pat in pats:
        pat_off = _HDR + _PAT * pat
        if cam is not None:
            b[pat_off + 2] = cam
        if mc is not None:
            b[pat_off + 1] = mc
        parts = _multipart_roles(b, pat_off, ())            # the boss as forked, before any row retypes a slot
        roles = _multipart_roles(b, pat_off, enemies)
        for e in enemies:
            _edit_placement(b, pat_off, e, typcount, roles)
        count = b[pat_off + 1]                              # every ACTIVE slot must be a valid, hittable type
        master = False
        for s in range(count):
            po = pat_off + 8 + _PUT * s
            if b[po] >= typcount:
                raise SceneEditError(f"active slot {s} (monster_count {count}) has enemy type {b[po]} >= "
                                     f"TypCount {typcount}; give it a 'type' of 0-{typcount - 1}")
            if not (b[po + 1] & _FLG_TARGETABLE):
                raise SceneEditError(f"active slot {s} (monster_count {count}) is not targetable -- set its "
                                     f"'type' so it becomes a normal attackable enemy (else the fight can't end)")
            if b[po + 1] & PUT_FLAG_MULTIPART:             # a slave hangs on the last master before it
                if b[po] == 0:
                    master = True
                elif not master:
                    raise SceneEditError(
                        f"active slot {s} (monster_count {count}) would spawn as a multipart SLAVE part (type "
                        f"{b[po]} with the multipart flag) with no master before it. The engine gives a slave no "
                        f"model of its own and hangs it on the last master before it in slot order (a type-0 slot "
                        f"with the flag; a master given another type is a normal enemy), so the battle crashes at "
                        f"start on a null master (btl_util.GetMasterEnemyBtlPtr, btl_init.OrganizeEnemyData). "
                        f"Give slot {s} a 'type' too (it then spawns as a normal enemy), or keep the master at type 0")
            elif s in parts:
                w = (f"slot {s} was the multipart boss's {parts[s].upper()}; its type {b[po]} spawns it as a normal "
                     f"enemy with its own model (a part keeps its role only while the master stays type 0 and a "
                     f"slave stays type > 0)")
                if w not in warnings:
                    warnings.append(w)

    # the AP reward is per-PATTERN (the gameplay-effective AP, awarded whole) -> write it to EVERY pattern so
    # whichever formation the engine rolls gives the authored AP.
    if ap is not None:
        for pat in range(patcount):
            struct.pack_into("<I", b, _HDR + _PAT * pat + 4, ap)

    # stats / rewards are per TYPE (one shared block; same-type slots share it) -> apply once (slot types are
    # uniform across patterns, so resolve each enemy's type from the representative pattern).
    rep = _HDR + _PAT * pats[0] + 8
    tuned_types: dict[int, int] = {}
    for e in enemies:
        slot = int(e["slot"])
        stat_keys = [k for k in e if k in _MON_FIELDS or k in _MON_ELEM_FIELDS
                     or k in _MON_STATUS_FIELDS or k in ("drop", "steal", "flags")]
        reskin_block = e.get("_reskin_block")              # a resolved real-donor block (build injects it)
        if not stat_keys and reskin_block is None:
            continue
        type_no = b[rep + _PUT * slot]
        if type_no in tuned_types and tuned_types[type_no] != slot:
            warnings.append(f"slots {tuned_types[type_no]} and {slot} share enemy type {type_no}; "
                            f"their stats/model are the SAME data -- slot {slot} wins")
        tuned_types.setdefault(type_no, slot)
        if type_no >= typcount:
            raise SceneEditError(f"slot {slot} references type {type_no} >= TypCount {typcount}")
        mon_off = mon_base + _MON * type_no
        if reskin_block is not None:                       # re-skin: transplant the donor's model+display block
            _apply_reskin_block(b, mon_off, reskin_block, slot)
        for k in stat_keys:
            if k in _MON_FIELDS:
                off, fmt = _MON_FIELDS[k]
                v = int(e[k])
                if not 0 <= v <= _MON_INT_MAX[fmt]:
                    raise SceneEditError(f"slot {slot} {k}={v} out of range (0-{_MON_INT_MAX[fmt]})")
                struct.pack_into(fmt, b, mon_off + off, v)
            elif k in _MON_ELEM_FIELDS:                    # null/absorb/half/weak: a 1-byte element bitmask
                try:
                    v = battlecsv.encode_elements(e[k])
                except ValueError as ex:
                    raise SceneEditError(f"slot {slot} {k}: {ex}")
                if not 0 <= v <= 0xFF:
                    raise SceneEditError(f"slot {slot} {k} bitmask {v} out of range (0-255)")
                b[mon_off + _MON_ELEM_FIELDS[k]] = v
            elif k in _MON_STATUS_FIELDS:                  # resist/auto/initial: a u32 BattleStatus mask
                try:
                    v = battlecsv.encode_status(e[k])
                except ValueError as ex:
                    raise SceneEditError(f"slot {slot} {k}: {ex}")
                struct.pack_into("<I", b, mon_off + _MON_STATUS_FIELDS[k], v & 0xFFFFFFFF)
            elif k == "flags":                             # per-enemy MON flags @48 (non_dying_boss / die_*)
                word = _encode_flags(e[k], slot)
                struct.pack_into("<H", b, mon_off + _MON_FLAGS_OFF, word)
                if word & MON_FLAG_NON_DYING_BOSS:         # inert under the default ini -- say so at the call site
                    warnings.append(NON_DYING_BOSS_WARNING.format(slot=slot))
            else:  # drop / steal: 4 item slots (id/name; 255 = none)
                base = mon_off + (20 if k == "drop" else 24)
                for i, iid in enumerate(_resolve_items(e[k], slot, k)):
                    b[base + i] = iid
    return bytes(b), warnings


def _multipart_roles(b, pat_off: int, enemies) -> dict:
    """``{slot: "master" | "slave"}`` -- the live parts of a multipart boss among one pattern's ACTIVE slots,
    or ``{}`` when a ``type`` row moves the master off type 0 (the boss is dissolved into normal enemies).

    The engine keys the role on TypeNo alone: a slot with FLG_MULTIPART is a SLAVE when its type is > 0 (no
    model of its own; it rides its master's -- ``BTL_SCENE.GetMonGeoID``, ``btl_init.cs:49-55``) and the MASTER
    when its type is 0 (the non-slave with ``info.multiple``, found as the last one before the slave in slot
    order -- ``btl_util.GetMasterEnemyBtlPtr``). A slave-shaped row with no master before it is NOT a part:
    33 stock scenes keep dormant ``(1, 3), (2, 3)`` rows past MonsterCount behind a normal slot 0 (PD_R004),
    and a ``type`` there spawns a normal enemy."""
    roles = {}
    master = False
    for s in range(min(b[pat_off + 1], 4)):
        po = pat_off + 8 + _PUT * s
        if b[po + 1] & PUT_FLAG_MULTIPART:
            if b[po] == 0:
                roles[s], master = "master", True
            elif master:
                roles[s] = "slave"
    for e in enemies:                                       # decided before any row applies: order-free
        try:
            slot, t = int(e["slot"]), int(e["type"])
        except (KeyError, TypeError, ValueError):
            continue                                        # no type, or a bad row _edit_placement reports
        if roles.get(slot) == "master" and t != 0:
            return {}
    return roles


def _edit_placement(b: bytearray, pat_off: int, e: dict, typcount: int, roles: dict) -> None:
    """Apply one [[scene.enemy]]'s slot TYPE + placement (pos/y/rot) within a single pattern. ``type`` makes the
    slot a normal targetable enemy, except on a live multipart part (``roles``) whose new type keeps its role
    (master = type 0, slave = type > 0): that stays the same part, multipart flag kept."""
    if "slot" not in e:
        raise SceneEditError("[[scene.enemy]] needs a 'slot' (0-3, the placement in the pattern)")
    slot = int(e["slot"])
    if not 0 <= slot < 4:
        raise SceneEditError(f"[[scene.enemy]] slot {slot} out of range (0-3)")
    put_off = pat_off + 8 + _PUT * slot
    if "type" in e:
        t = int(e["type"])
        if not 0 <= t < typcount:
            raise SceneEditError(f"slot {slot} type {t} out of range (0-{typcount - 1}); must be an enemy "
                                 f"type ALREADY in this scene, so the forked raw17/GEO/AI covers it")
        keep = roles.get(slot) == ("master" if t == 0 else "slave")
        b[put_off] = t
        b[put_off + 1] = _FLG_TARGETABLE | (PUT_FLAG_MULTIPART if keep else 0)   # the same part, or a normal enemy
        # GROUND it: default an activated slot's height to slot 0's Ypos (a real on-ground enemy). Explicit y wins.
        struct.pack_into("<h", b, put_off + 6, struct.unpack_from("<h", b, pat_off + 8 + 6)[0])
    if "pos" in e:
        pos = list(e["pos"])
        if len(pos) not in (2, 3):
            raise SceneEditError(f"[[scene.enemy]] slot {slot}: pos must be [x, z] or [x, y, z]")
        struct.pack_into("<h", b, put_off + 4, _clamp_i16(int(pos[0])))    # Xpos
        struct.pack_into("<h", b, put_off + 8, _clamp_i16(int(pos[-1])))   # Zpos
        if len(pos) == 3:
            struct.pack_into("<h", b, put_off + 6, _clamp_i16(int(pos[1])))  # Ypos (height)
    if "y" in e:
        struct.pack_into("<h", b, put_off + 6, _clamp_i16(int(e["y"])))
    if "rot" in e:
        struct.pack_into("<h", b, put_off + 10, _clamp_i16(int(e["rot"])))


def _encode_flags(value, slot) -> int:
    """A ``[[scene.enemy]] flags`` value -> a u16. Accepts a list of NAMES (``_MON_FLAG_NAMES``, OR'd), a single
    name, or a raw int (passes the unnamed high bits through to the enemy's AI)."""
    if isinstance(value, bool):
        raise SceneEditError(f"slot {slot} flags can't be a boolean")
    if isinstance(value, int):
        if not 0 <= value <= 0xFFFF:
            raise SceneEditError(f"slot {slot} flags {value} out of range (0-65535)")
        return value
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list):
        raise SceneEditError(f"slot {slot} flags must be a name / list of names {sorted(_MON_FLAG_NAMES)} "
                             f"or a raw int")
    if names and all(isinstance(n, int) and not isinstance(n, bool) for n in names):
        return _or_raw_bits(names, lambda n: f"slot {slot} flags {n} out of range (0-65535)")  # the [9] round-trip of `flags = 9`
    bits = 0
    for nm in names:
        key = str(nm).strip().lower()
        if key not in _MON_FLAG_NAMES:
            raise SceneEditError(f"slot {slot} unknown enemy flag {nm!r}; known: {sorted(_MON_FLAG_NAMES)} "
                                 f"(or pass a raw int)")
        bits |= _MON_FLAG_NAMES[key]
    return bits


def _or_raw_bits(ints, err) -> int:
    """OR a list of raw u16 ints into one flag word (the GUI round-trip of a raw-int `flags = N`: a STRLIST
    re-parses `N` to the one-int list `[N]`, which must mean the same raw word, not a flag NAMED `N`)."""
    word = 0
    for n in ints:
        if not 0 <= n <= 0xFFFF:
            raise SceneEditError(err(n))
        word |= n
    return word


def _encode_scene_flags(value, current: int) -> int:
    """A ``[scene] flags`` value -> the new header Flags u16. A list of NAMES (``_SCENE_FLAG_NAMES``) CLEARS the
    4 known bits in ``current`` then ORs the named ones (preserving any other header bit); a raw int REPLACES the
    whole word. The encounter RULES: preemptive / back_attack / no_exp / no_escape (can't-flee)."""
    if isinstance(value, bool):
        raise SceneEditError("[scene] flags can't be a boolean (use a name list or a raw int)")
    if isinstance(value, int):
        if not 0 <= value <= 0xFFFF:
            raise SceneEditError(f"[scene] flags {value} out of range (0-65535)")
        return value
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list):
        raise SceneEditError(f"[scene] flags must be a name / list of names {sorted(_SCENE_FLAG_NAMES)} or a raw int")
    if names and all(isinstance(n, int) and not isinstance(n, bool) for n in names):
        return _or_raw_bits(names, lambda n: f"[scene] flags {n} out of range (0-65535)")  # the [9] round-trip of `flags = 9`
    bits = current & ~_SCENE_FLAG_MASK
    for nm in names:
        key = str(nm).strip().lower()
        if key not in _SCENE_FLAG_NAMES:
            raise SceneEditError(f"[scene] unknown flag {nm!r}; known: {sorted(_SCENE_FLAG_NAMES)} (or a raw int)")
        bits |= _SCENE_FLAG_NAMES[key]
    return bits


def _clamp_i16(v: int) -> int:
    return max(-32768, min(32767, v))


def _resolve_items(value, slot: int, key: str) -> list[int]:
    if not isinstance(value, list) or len(value) != 4:
        raise SceneEditError(f"slot {slot} {key} must be a list of exactly 4 items "
                             f"(name/id; use \"none\" or 255 for an empty slot)")
    out = []
    for it in value:
        if isinstance(it, str) and it.strip().lower() in ("none", "", "-"):
            out.append(255)
        else:
            out.append(items.resolve(it))
    return out


def validate_scene(raw16: bytes, scene: dict) -> list[str]:
    """Offline problems (empty => OK). Re-runs the edit on a copy to surface any error as a message."""
    try:
        _, warnings = apply_scene_edits(raw16, scene)
        return []
    except (SceneEditError, ValueError) as e:
        return [str(e)]
