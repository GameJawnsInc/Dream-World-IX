r"""THE HOST'S PURE PARTS -- carried VERBATIM from ``studies/custom-summons/headless/sfx_host.py``.

THIS IS A CARRY, NOT A REWRITE (the ``summons/mips.py`` precedent): the plugin's request and init structs,
the start signal, the dice, the VRAM model, the stub host callback (``SFXData.BattleCallbackDummy`` /
``SFX.BattleCallback``, both transcribed from Memoria's open source), the primitive decoder and the per-run
summary are the study's own lines, written here by ``studies/custom-summons/headless/carry_kit_core.py``
and never edited by hand, so the kit host plays a container exactly as the calibrated study host does.
``tests/test_sfxhost.py`` fences the text (everything below the imports IS the study's spans, both ways);
``studies/custom-summons/headless/kit_host_parity.py`` holds the behaviour equal over the stock corpus.
The study file is left untouched (its census boards, gates and study tools patch module globals of their
own copy).

Not carried here: the study's staging, child relaunch, census and CLI (the kit's are ``stage.py`` and
``child.py``), and ``set_roll`` (the kit seeds the generator through ``memory.PinnedImage``, which re-checks
the loaded module before writing).

Pure: ``ctypes`` appears only to read and write the plugin's buffers inside the child; nothing here loads
a DLL, touches the install or writes a file.
"""
from __future__ import annotations

import ctypes as C
import hashlib
import struct
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

#: A node translation beyond this is recycled-arena garbage, not a pose (s58's SaneMaxTrans).
SANE_MAX_TRANS = 1 << 24

# ============================================================== the plugin's own structs (SFX.cs)
#: ``BTL_DATA_INIT`` -- 32 bytes: 8 bytes of flags, enemy/geo radius + geo height (s32 x3),
#: btl_id (u16) + pad, 4 bytes, weapon offsets (s16 x2).
BTL_DATA_INIT_SIZE = 32
#: ``SFX_INIT_PARAM`` -- pad0[2], FixedCamera1/2, putX/putZ, 8 x BTL_DATA_INIT, camMat[9], camTrans[3],
#: camProj, pad. 300 bytes under the default marshalling; we hand over a zeroed 512.
INIT_PARAM_BUF = 512
INIT_ACTORS_OFF = 8
#: ``S_Eff_Req_Org`` -- 14 x BTL_DATA_REQ (u16 btl_id + pad), trgno, rtrgno, monbone0/1, trgcpos xyz +
#: pad, flgs, arg0 = 72 bytes.
REQ_SIZE = 72
REQ_TRG0_OFF = 8
REQ_TRGNO_OFF = 56
REQ_FLGS_OFF = 68
#: ``flgs`` bit 0: the native program SKIPS ITS OWN CASTER CHANNEL (the chant burst and the wait on the
#: caster's animation). The legacy engine sets it in three places, none with a chant (``btlseq.SeqExecVfx``:
#: raw17 code 26, "set spell animation" WITHOUT channel; ``SysPhantom``/``SysLastPhoenix``; a reflected spell). SFXRework
#: sets it on EVERY cast -- ``UnifiedBattleSequencer`` ``LoadSFX``: ``sfxArg[3] = 1`` (its commented-out
#: neighbour names the bit ``SkipChannel``) -- because the text sequence's own ``Channel`` op does the chant.
REQ_SKIP_CHANNEL = 1
#: who casts -> (exe, trg0) btl_ids. With bit 0 set a program cast by an ENEMY waits for the start signal
#: (``signal_start``) and runs on its own timeline: Goblin Punch draws f33-63 from an enemy, f42-72 from a player.
CASTERS = {"player": (1, 16), "enemy": (16, 1)}

N_ACTORS = 8


def build_init_param(geo_radius: int = 256, geo_height: int = 1024) -> bytearray:
    """The stock debug-room ``SFX_INIT_PARAM``: actor i has btl_id ``1 << i``; 0-3 are players."""
    buf = bytearray(INIT_PARAM_BUF)
    for i in range(N_ACTORS):
        off = INIT_ACTORS_OFF + BTL_DATA_INIT_SIZE * i
        buf[off + 0] = 1 if i < 4 else 0                         # bi_player
        buf[off + 1] = i                                         # bi_slot_no
        struct.pack_into("<iii", buf, off + 8, 0, geo_radius, geo_height)
        struct.pack_into("<H", buf, off + 20, 1 << i)            # btl_id
    return buf


def build_request(exe: int = 1, trg0: int = 16, flgs: int = REQ_SKIP_CHANNEL) -> bytearray:
    """``SFX.SetDebug()``'s actors -- caster = party slot 0 (btl_id 1), one target = enemy 0 (btl_id 16) --
    with the ``flgs`` an SFXRework cast carries (``REQ_SKIP_CHANNEL``; pass 0 for a legacy request)."""
    buf = bytearray(128)
    struct.pack_into("<H", buf, 0, exe)
    struct.pack_into("<H", buf, REQ_TRG0_OFF, trg0)
    buf[REQ_TRGNO_OFF] = 1
    struct.pack_into("<H", buf, REQ_FLGS_OFF, flgs)
    return buf


def request_for(mode: str = "rework", caster: str = "player") -> bytearray:
    """The request the live game hands ``SFX_Play`` in ``mode``, cast by a ``caster`` of ``CASTERS``.

    THIS is what set the frame offset the cast battery measured (``tier-w/CAST-BATTERY.md``): the host used
    to send ``flgs = 0``, so every program ran its own channel first -- a caster burst no cast draws, and a
    wait that put the three short summon cuts and Magic Hammer 19 frames late."""
    if caster not in CASTERS:
        raise ValueError("caster must be one of %s, not %r" % (sorted(CASTERS), caster))
    exe, trg0 = CASTERS[caster]
    return build_request(exe, trg0, REQ_SKIP_CHANNEL if mode == "rework" else 0)


def signal_start(dll, req) -> None:
    """``SFX.SetTaskMonsteraStart()`` (``SFX_SendIntData(9, 0, 0, 0)``), sent where the engine sends it: once,
    before the FIRST ``SFX_Update`` of a request with bit 0 set (``SFXDataMesh.Runtime.Load``; the
    pre-recorded ``SFXData.LoadSFXRawLoop`` sends it for an enemy caster only). An enemy's program waits on
    it and never draws without it; a player's runs the same with or without (11 effects measured)."""
    if struct.unpack_from("<H", req, REQ_FLGS_OFF)[0] & REQ_SKIP_CHANNEL:
        dll.SFX_SendIntData.argtypes = [C.c_int32] * 4
        dll.SFX_SendIntData.restype = C.c_int32
        dll.SFX_SendIntData(9, 0, 0, 0)


# ============================================================== the dice (the programs' random generator)
#: An effect program draws its random numbers from ONE generator: the ANSI C ``rand()`` LCG, inlined, on a
#: state word in the plugin's data (tier-r ``CALLBACK-OPS.md``, HLE ops 48 / 49 / 50). The word loads as 0
#: and nothing reseeds it between effects, so in a battle an effect starts from whatever the effects before
#: it left. This is the word's RVA in the pinned x64 build (``seed_probe.py calibrate`` is its check).
SEED_RVA = 0x3231DC
LCG_A, LCG_C = 1103515245, 12345


def roll_seed(roll: int, initial: int = 0) -> int:
    """The generator's state for ROLL ``roll``. Roll 0 is the word as the DLL loads it: a fresh process,
    which in game is the first effect a launch plays -- and from 0 the generator's first value is 0, so
    roll 0 always rolls low first. Rolls 1.. are spread over the 32-bit state space, the same on every run."""
    return initial if roll == 0 else (roll * 0x9E3779B9) & 0xFFFFFFFF


# ============================================================== VRAM (1024 x 512 halfwords)
class Vram:
    W, H = 1024, 512

    def __init__(self) -> None:
        self.mem = bytearray(self.W * self.H * 2)

    def _clip(self, x, y, w, h):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.W, x + w), min(self.H, y + h)
        return x0, y0, x1, y1

    def load(self, x: int, y: int, w: int, h: int, src: bytes) -> None:
        """Host->VRAM. ``src`` is ``w*h`` halfwords, row-major."""
        x0, y0, x1, y1 = self._clip(x, y, w, h)
        for row in range(y0, y1):
            s = ((row - y) * w + (x0 - x)) * 2
            d = (row * self.W + x0) * 2
            self.mem[d:d + (x1 - x0) * 2] = src[s:s + (x1 - x0) * 2]

    def store(self, x: int, y: int, w: int, h: int) -> bytes:
        """VRAM->host, ``w*h`` halfwords; outside VRAM reads as zero."""
        out = bytearray(w * h * 2)
        x0, y0, x1, y1 = self._clip(x, y, w, h)
        for row in range(y0, y1):
            d = ((row - y) * w + (x0 - x)) * 2
            s = (row * self.W + x0) * 2
            out[d:d + (x1 - x0) * 2] = self.mem[s:s + (x1 - x0) * 2]
        return bytes(out)

    def move(self, sx: int, sy: int, w: int, h: int, dx: int, dy: int) -> None:
        self.load(dx, dy, w, h, self.store(sx, sy, w, h))


# ============================================================== the stub host (SFXData.BattleCallbackDummy)
class Actor:
    __slots__ = ("btl_id", "player", "pos", "base_pos", "rot", "scale", "anim", "anim_frame",
                 "stop_anim", "disappear", "mesh_count", "target", "slave", "cmd_idle", "flags")

    def __init__(self, btl_id: int, player: bool) -> None:
        self.btl_id = btl_id
        self.player = player
        self.pos = [0, 0, 0]          # PSX units; y is down
        self.base_pos = [0, 0, 0]
        self.rot = [0, 0, 0]          # PSX angle units (4096 = 360 degrees)
        self.scale = [4096, 4096, 4096]
        self.anim = 0
        self.anim_frame = 0
        self.stop_anim = 0
        self.disappear = 0
        self.mesh_count = 1
        self.target = 1
        self.slave = 0
        self.cmd_idle = 0
        self.flags = 0


def _s16(v: int) -> int:
    return max(-32768, min(32767, int(v)))


class Host:
    """The plugin's view of the battle. ``callback`` is what ``SFX_InitSystem`` is handed.

    Two answer sets, both transcribed from Memoria's open source:

    * ``mode="rework"`` (DEFAULT -- what the live game runs): ``SFXData.BattleCallbackDummy`` with
      ``BattleCallbackDummyLoadImages = true``, the callback ``SFXDataMesh.Runtime.Begin`` installs
      for every SFXRework cast (SFXRework is forced at Speed >= 3, and on by default). VRAM traffic
      is live; sounds, fades, damage points and every SET call are swallowed; the animation queries
      answer a literal 1 (frame count AND current frame); Stop Animation echoes its argument.
    * ``mode="legacy"``: ``SFX.BattleCallback`` (SFXRework = 0) -- stateful positions, angles and
      animation frames (``motion_frames`` long), the previous stop-animation value returned.

    Either way every code is counted, and the ones a study cares about (sounds, effect/figure points,
    intensity, VRAM traffic) are logged per frame even where the live game swallows them -- the
    log says what the PROGRAM asked for, not what Unity did with it.
    """

    def __init__(self, mode: str = "rework", motion_frames: int = 1, alive_players: int = 4) -> None:
        if mode not in ("rework", "legacy"):
            raise ValueError("mode must be 'rework' or 'legacy', not %r" % mode)
        self.mode = mode
        self.motion_frames = max(1, int(motion_frames))
        self.alive_players = alive_players
        self.actors = {1 << i: Actor(1 << i, i < 4) for i in range(N_ACTORS)}
        self.vram = Vram()
        self.frame = -1                      # -1 = during SFX_Play
        self.codes: Counter = Counter()
        self.events: List[Tuple[int, str, tuple]] = []    # (frame, kind, args)
        self.vram_ops: List[Tuple[int, str, tuple]] = []
        self.bg_intensity = 128
        self.errors: List[str] = []

    # ---- small helpers
    def _log(self, kind: str, *args) -> None:
        self.events.append((self.frame, kind, args))

    @staticmethod
    def _put(p: int, data: bytes) -> None:
        if p:
            C.memmove(p, data, len(data))

    @staticmethod
    def _get(p: int, n: int) -> bytes:
        return C.string_at(p, n) if p else b"\0" * n

    def tick(self) -> None:
        """Legacy mode: advance every looping actor animation by one frame (the battle animator)."""
        if self.mode == "legacy":
            for a in self.actors.values():
                a.anim_frame = (a.anim_frame + 1) % self.motion_frames

    # ---- the callback
    def callback(self, full: int, a0: int, a1: int, a2: int, a3: int, p) -> int:
        try:
            return self._dispatch(full, a0, a1, a2, a3, int(p or 0))
        except Exception as e:                     # never unwind into native code
            self.errors.append("code %d: %r" % ((full >> 24) & 0xFF, e))
            return 0

    def _dispatch(self, full: int, a0: int, a1: int, a2: int, a3: int, p: int) -> int:
        code = (full >> 24) & 0xFF
        self.codes[code] += 1
        rework = self.mode == "rework"
        if code == 100:                            # LOAD_IMAGE [x,y,w,h] <- p
            if a2 > 0 and a3 > 0:
                self.vram.load(a0, a1, a2, a3, self._get(p, a2 * a3 * 2))
            self.vram_ops.append((self.frame, "load", (a0, a1, a2, a3)))
            return 0
        if code == 32:                             # play/stop sound: a0 mode, a1 id (rework: swallowed)
            self._log("sound", a0, a1, a2)
            return 0
        if code == 101:                            # STORE_IMAGE [x,y,w,h] -> p
            if a2 > 0 and a3 > 0:
                self._put(p, self.vram.store(a0, a1, a2, a3))
            self.vram_ops.append((self.frame, "store", (a0, a1, a2, a3)))
            return 0
        if code == 102:                            # MOVE_IMAGE p=[sx,sy,w,h] -> (a0,a1)
            sx, sy, w, h = struct.unpack("<4h", self._get(p, 8))
            if w > 0 and h > 0:
                self.vram.move(sx, sy, w, h, a0, a1)
            self.vram_ops.append((self.frame, "move", (sx, sy, w, h, a0, a1)))
            return 0
        if code == 117:
            return self.bg_intensity
        if code == 118:                            # rework: swallowed (the .seq owns fades)
            if not rework:
                self.bg_intensity = a0
            self._log("bg_intensity", a0, a1)
            return 0
        if code == 113:
            self._log("title", a0, a1)
            return 0
        if code == 121:                            # member_flag: party btl_ids still in battle
            return 0x0F
        if code == 123:
            return self.alive_players
        if code in (110, 111, 112, 114, 115, 116, 119, 120, 122, 124, 125):
            return 0
        return self._actor_code(code, full & 0xFF, a0, a1, a2, a3, p)

    def _actor_code(self, code, btlid, a0, a1, a2, a3, p) -> int:
        act = self.actors.get(btlid)
        if act is None:                            # no such unit: the engine's own fallback
            return 1 if code == 9 else 0
        rework = self.mode == "rework"
        if code == 23:
            self._log("effect_point", btlid, a0, a1)
            return 0
        if code == 24:
            self._log("figure_point", btlid, a0, a1)
            return 0
        if code == 25:
            self._log("show_mesh", btlid, a0, a1)
            return 0
        if code in (29, 30, 31):
            self._log("sound_actor", code, btlid, a0, a1)
            return 0
        if code == 12:
            self._log("motion", btlid, a0)
        if rework and code in (2, 4, 6, 11, 12, 16, 17, 18, 19, 20, 21, 22, 27, 28, 33):
            return 0                               # BattleCallbackDummy: every SET is a no-op
        if code == 1:                              # Get Position
            src = act.pos if a0 in (0, 2) else act.base_pos
            if a0 in (0, 1):
                self._put(p, struct.pack("<3h", *map(_s16, src)))
            elif a0 in (2, 3):                     # 2D: x and z only
                self._put(p, struct.pack("<h", _s16(src[0])))
                self._put(p + 4 if p else 0, struct.pack("<h", _s16(src[2])))
            return 0
        if code == 2:                              # Set Position (legacy)
            act.pos = list(struct.unpack("<3h", self._get(p, 6)))
            return 0
        if code == 3:                              # Get Angles
            r = [0, 0, 0] if a0 == 0 else act.rot
            if a0 == 3:
                self._put(p, struct.pack("<h", _s16(r[0])))
                self._put(p + 4 if p else 0, struct.pack("<h", _s16(r[2])))
            else:
                self._put(p, struct.pack("<3h", *map(_s16, r)))
            return 0
        if code == 4:                              # Set Angles (legacy)
            if a0 == 2:
                act.rot = list(struct.unpack("<3h", self._get(p, 6)))
            return 0
        if code == 5:                              # Get Size -- three s32, fp12
            self._put(p, struct.pack("<3i", *act.scale))
            return 0
        if code == 7:
            return act.flags
        if code == 9:                              # Current animation's frame count
            return 1 if rework else self.motion_frames
        if code == 10:                             # Current animation's current frame
            return 1 if rework else act.anim_frame
        if code == 11:                             # Set frame, clamped to the last (legacy)
            act.anim_frame = min(max(0, a0), self.motion_frames - 1)
            return 0
        if code == 12:                             # Set animation (legacy)
            act.anim = a0
            act.anim_frame = 0
            return 0
        if code == 13:                             # Stop animation
            if rework:
                return a0
            old, act.stop_anim = act.stop_anim, a0 & 0xFF
            return old
        if code == 14:                             # Get Bone Stance (a0 = mode, a1 = bone)
            x, y, z = act.pos
            if a0 == 0:
                self._put(p, struct.pack("<3h", _s16(x), _s16(y), _s16(z)))
            elif a0 == 1:
                return int(y)                      # -(Unity m13) == the PSX y of the bone
            elif a0 == 2:                          # PSXMAT r[9] s16, pad s16, t[3] s32 (identity, managed signs)
                self._put(p, struct.pack("<9hh3i", -4096, 0, 0, 0, 4096, 0, 0, 0, 4096, 0, x, y, z))
            return 0
        if code == 15:
            return 1 if rework else act.target
        if code == 17:
            return 1 if act.disappear else 0
        if code == 18:
            act.disappear = a0
            return 0
        if code == 21:
            return act.cmd_idle
        if code == 22:
            return act.slave
        if code == 26:
            return act.mesh_count
        return 0                                   # 6, 8, 16, 19, 20, 27, 28, 33, ... : nothing to model


# ============================================================== primitive decoding (PSX libgpu)
POLY_FT3, POLY_FT4, POLY_GT3, POLY_GT4 = 0x24, 0x2C, 0x34, 0x3C
SPRT, SPRT_8, SPRT_16 = 0x64, 0x74, 0x7C
DR_TPAGE, DR_MOVE = 0xE1, 0xE7
#: (uv word indices, clut word, tpage word, xy word indices) inside the body that follows the tag
POLY_UV = {
    POLY_FT3: ((2, 4, 6), 2, 4, (1, 3, 5)),
    POLY_FT4: ((2, 4, 6, 8), 2, 4, (1, 3, 5, 7)),
    POLY_GT3: ((2, 5, 8), 2, 5, (1, 4, 7)),
    POLY_GT4: ((2, 5, 8, 11), 2, 5, (1, 4, 7, 10)),
}
#: The PSX framebuffer the plugin projects into (OFX/OFY = 160/120). A prim whose screen box misses it
#: is emitted but cannot be seen -- widescreen only adds columns the stock framing never authored for.
SCREEN_W, SCREEN_H = 320, 240
BPP_NAMES = {0: 4, 1: 8, 2: 15, 3: 15}


def tpage_fields(tp: int) -> Tuple[int, int, int, int]:
    """tpage word -> (page_x halfwords, page_y lines, abr, bpp)."""
    return (tp & 0xF) * 64, ((tp >> 4) & 1) * 256, (tp >> 5) & 3, BPP_NAMES[(tp >> 7) & 3]


def clut_fields(cw: int) -> Tuple[int, int]:
    return (cw & 0x3F) * 16, (cw >> 6) & 0x1FF


def sampled_rect(tp: int, umin: int, umax: int, vmin: int, vmax: int) -> Tuple[int, int, int, int, int]:
    """The VRAM halfword rect ``(x0, y0, x1, y1)`` a UV box samples under tpage ``tp``, plus its bpp.

    4bpp packs 4 texels per halfword, 8bpp 2, 15bpp 1 -- the page-span rule (G1): an 8bpp page covers
    two 64-halfword columns, a 15bpp one four."""
    px, py, _, bpp = tpage_fields(tp)
    div = {4: 4, 8: 2, 15: 1}[bpp]
    return px + umin // div, py + vmin, px + umax // div, py + vmax, bpp


def cells_of(rect: Tuple[int, int, int, int]) -> List[Tuple[int, int]]:
    """The kit's 64x128 VRAM cells a halfword rect touches (``cell.sN.x<X>_y<Y>`` naming)."""
    x0, y0, x1, y1 = rect
    x0, x1 = max(0, x0), min(1023, x1)
    y0, y1 = max(0, y0), min(511, y1)
    return [(cx, cy) for cx in range(x0 // 64 * 64, x1 + 1, 64)
            for cy in range(y0 // 128 * 128, y1 + 1, 128)]


def _on_screen(xs, ys) -> bool:
    return max(xs) >= 0 and min(xs) < SCREEN_W and max(ys) >= 0 and min(ys) < SCREEN_H


def _xy(word: int) -> Tuple[int, int]:
    return C.c_int16(word & 0xFFFF).value, C.c_int16(word >> 16).value


class PrimStats:
    """Everything a run keeps from the prim stream: counts, a stream hash, DR_MOVEs, sampled cells.

    "Sampled" means a textured prim the plugin EMITTED reads that VRAM cell; ``on_screen`` counts the
    ones whose screen box meets the PSX framebuffer. Neither is a claim that Unity drew a visible
    pixel: blending, transparent texels and the managed renderer sit between the two."""

    def __init__(self) -> None:
        self.codes: Counter = Counter()
        self.sha = hashlib.sha256()
        self.dr_moves: Dict[tuple, List[int]] = defaultdict(list)     # (src,size,dst) -> frames
        self.samples: Counter = Counter()          # (tpage, clut, umin, umax, vmin, vmax, on_screen) -> prims
        self.sample_frames: Dict[tuple, List[int]] = {}
        self.tpage_state = 0
        self.total = 0

    def add(self, frame: int, code: int, body: bytes, otz: int) -> None:
        self.total += 1
        self.codes[code] += 1
        self.sha.update(body)
        self.sha.update(struct.pack("<i", otz))
        base = code & 0xFC
        if base in POLY_UV and code & 0x04:        # bit 2 set = textured (FT/GT)
            uvw, ci, ti, xyw = POLY_UV[base]
            words = struct.unpack_from("<%dI" % (len(body) // 4), body)
            if max(uvw) >= len(words):
                return
            us = [words[i] & 0xFF for i in uvw]
            vs = [(words[i] >> 8) & 0xFF for i in uvw]
            pts = [_xy(words[i]) for i in xyw]
            on = _on_screen([x for x, _ in pts], [y for _, y in pts])
            self._sample(frame, words[ti] >> 16, words[ci] >> 16, us, vs, on)
        elif base in (SPRT, SPRT_8, SPRT_16) and code & 0x04:
            words = struct.unpack_from("<%dI" % (len(body) // 4), body)
            if len(words) < 3:
                return
            u, v, cw = words[2] & 0xFF, (words[2] >> 8) & 0xFF, words[2] >> 16
            if base == SPRT and len(words) >= 4:
                w, h = words[3] & 0xFFFF, words[3] >> 16
            else:
                w = h = 8 if base == SPRT_8 else 16
            x, y = _xy(words[1])
            self._sample(frame, self.tpage_state, cw, [u, min(255, u + max(0, w - 1))],
                         [v, min(255, v + max(0, h - 1))], _on_screen([x, x + w], [y, y + h]))
        elif code == DR_TPAGE and len(body) >= 4:
            self.tpage_state = struct.unpack_from("<I", body)[0] & 0x1FF
        elif code == DR_MOVE and len(body) >= 16:
            _, w1, w2, w3 = struct.unpack_from("<4I", body)
            key = ((w1 >> 16, w1 & 0xFFFF), (w2 >> 16, w2 & 0xFFFF), (w3 >> 16, w3 & 0xFFFF))
            self.dr_moves[key].append(frame)

    def _sample(self, frame, tp, cw, us, vs, on: bool = True) -> None:
        key = (tp & 0x1FF, cw, min(us), max(us), min(vs), max(vs), bool(on))
        self.samples[key] += 1
        fr = self.sample_frames.get(key)
        if fr is None:
            self.sample_frames[key] = [frame, frame]
        else:
            fr[1] = frame

    def sampled_cells(self) -> Dict[str, dict]:
        """``"x704_y384@8"`` -> {prims, on_screen, cluts, frames} over every textured prim sampling it."""
        out: Dict[str, dict] = {}
        for key, n in self.samples.items():
            tp, cw, umin, umax, vmin, vmax, on = key
            x0, y0, x1, y1, bpp = sampled_rect(tp, umin, umax, vmin, vmax)
            for cx, cy in cells_of((x0, y0, x1, y1)):
                name = "x%d_y%d@%d" % (cx, cy, bpp)
                d = out.setdefault(name, {"prims": 0, "on_screen": 0, "cluts": set(), "frames": [1 << 30, -1]})
                d["prims"] += n
                d["on_screen"] += n if on else 0
                d["cluts"].add("%d,%d" % clut_fields(cw))
                f0, f1 = self.sample_frames[key]
                d["frames"] = [min(d["frames"][0], f0), max(d["frames"][1], f1)]
        for d in out.values():
            d["cluts"] = sorted(d["cluts"])
        return out

    def dr_move_cells(self) -> Dict[str, dict]:
        """Blit destinations as cells: ``"x704_y384"`` -> {blits, from: [source cells], frames}."""
        out: Dict[str, dict] = {}
        for (src, size, dst), frames in self.dr_moves.items():
            if src[0] < 320 and src[1] < 240:      # a screen grab (SFXScreenShot), not a VRAM move
                continue
            for cell in cells_of((dst[0], dst[1], dst[0] + size[0] - 1, dst[1] + size[1] - 1)):
                d = out.setdefault("x%d_y%d" % cell, {"blits": 0, "from": set(), "frames": [1 << 30, -1]})
                d["blits"] += len(frames)
                for sc in cells_of((src[0], src[1], src[0] + size[0] - 1, src[1] + size[1] - 1)):
                    d["from"].add("x%d_y%d" % sc)
                d["frames"] = [min(d["frames"][0], frames[0]), max(d["frames"][1], frames[-1])]
        for d in out.values():
            d["from"] = sorted(d["from"])
        return out


def h_changes(rows: Sequence[dict]) -> List[Tuple[int, int]]:
    """``(frameIndex, H)`` wherever the projection distance changes, after the first frame."""
    out = []
    for prev, cur in zip(rows, rows[1:]):
        if cur.get("H") is not None and cur["H"] != prev.get("H"):
            out.append((cur["frame"], cur["H"]))
    return out


def creature_window(rows: Sequence[dict]) -> Optional[Tuple[int, int, int]]:
    """``(first, last, count)`` frameIndex of frames with an active summon slot, bones and a sane node 0."""
    w = [r["frame"] for r in rows if r.get("active") and r.get("bones") and r.get("t0")
         and max(abs(v) for v in r["t0"]) < SANE_MAX_TRANS]
    return (w[0], w[-1], len(w)) if w else None


def summarize(effnum, blob, rows, prims: PrimStats, host: Host, ended, pinned, motion_frames) -> dict:
    nz = [r["frame"] for r in rows if r["prims"]]
    return {
        "effect": effnum,
        "container_sha256": hashlib.sha256(blob).hexdigest(),
        "host_mode": host.mode,
        "motion_frames": motion_frames,
        "frames": len(rows),
        "ended_at": ended,
        "native_frame_index": rows[-1]["frame"] if rows else None,
        "prims_total": prims.total,
        "prim_frames": [nz[0], nz[-1], len(nz)] if nz else None,
        "max_prims_per_frame": max((r["prims"] for r in rows), default=0),
        "camera_frames": sum(1 for r in rows if r["cam"]),
        "stream_sha256": prims.sha.hexdigest(),
        "prim_codes": {"0x%02X" % k: v for k, v in sorted(prims.codes.items())},
        "pinned_layout": pinned,
        "h_changes": h_changes(rows) if pinned else None,
        "creature_window": creature_window(rows) if pinned else None,
        "sampled_cells": prims.sampled_cells(),
        "dr_move_dst_cells": prims.dr_move_cells(),
        "callbacks": {str(k): v for k, v in sorted(host.codes.items())},
        "vram_ops": Counter(k for _, k, _ in host.vram_ops),
        "vram_uploads": [list(a) for f, k, a in host.vram_ops if k == "load"],
        "events": [[f, k, list(a)] for f, k, a in host.events if k != "motion"],
        "motions": [[f, list(a)] for f, k, a in host.events if k == "motion"],
        "host_errors": host.errors,
    }


# ============================================================== the parent: classify the child
RESULT_TAG = "HXRESULT "


def classify(rc: Optional[int], stderr: str, timed_out: bool, have_result: bool) -> str:
    """ok / assert / timeout / crash / error -- the verdict a census row carries."""
    if timed_out:
        return "timeout"
    if rc == 0 and have_result:
        return "ok"
    if "Assertion failed" in (stderr or ""):
        return "assert"
    if rc not in (0, 1):
        return "crash"
    return "error"
