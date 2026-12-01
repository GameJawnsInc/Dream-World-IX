r"""THE PLUGIN'S MEMORY -- every pinned read and the only two writes, behind one seam and one check.

The headless host reads the user's own ``FF9SpecialEffectPlugin.dll`` at fixed offsets (the summon slot,
the GTE camera; for the viewing export also the creature's anchor and composed bones, and this tick's
packet arena bounds -- the drawn test) and may write exactly two words into it:

* the random generator's state word, only when a run asks for a roll other than 0 (:meth:`PinnedImage.set_seed`);
* the summon record's body-hide mask -- the same u32 field the engine's s58 hybrid drive writes, here all
  ones (every mesh hidden) -- (:meth:`PinnedImage.hide_creature`; the viewing plan's particle rung uses it).

Besides these two, the host writes only where the plugin asks it to: its callback answers requests
(Get Position / Angles / Size / Bone Stance, a STORE_IMAGE's VRAM copy) into the buffers the plugin hands
it, as Memoria's own battle callback does (``core.Host``).

Offsets are true only for the build they were measured on, so nothing here touches the plugin's memory
until :class:`PinnedImage` has checked the module it is about to touch: the DLL FILE the child loaded must
hash to a build in ``ff9mapkit.sfxplugin.PINNED_BUILDS`` of this process's arch (the caller passes that
hash, computed by the child itself from the file it loads), and the LOADED IMAGE's PE header must carry
that pin's machine, link stamp and image size (the three identity fields the engine's s152 check reads,
behind the same guards: ``e_lfanew`` within ``[0x40, 0xF00]`` and the PE32+ optional-header magic). A write
re-checks the header first. On any mismatch nothing is read or written.

:class:`Memory` is the seam: :class:`ProcessMemory` is the child's own address space (``ctypes``);
:class:`BufferMemory` is a bytearray at a fake base, which is how the tests drive every read and write
without a DLL.
"""
from __future__ import annotations

import ctypes as C
import struct
import sys
from typing import Optional, Tuple

from .. import sfxplugin
from . import core

__all__ = ["Memory", "ProcessMemory", "BufferMemory", "PinError", "PinnedImage", "pe_identity",
           "psx_matrix", "CREATURE_KEYS", "PROP_KEYS", "ARENA_MAX", "GEOM_MAX_BONES", "GEOM_MAX_MESHES",
           "GEOM_MAX_VERTS"]


class Memory:
    """Read/write raw bytes at absolute addresses."""

    def read(self, addr: int, n: int) -> bytes:                  # pragma: no cover - interface
        raise NotImplementedError

    def write(self, addr: int, data: bytes) -> None:             # pragma: no cover - interface
        raise NotImplementedError

    def try_read(self, addr: int, n: int) -> Optional[bytes]:
        """``read``, or None where the address cannot be read -- for a pointer the PLUGIN stored, which a
        stale or torn record can leave pointing anywhere."""
        if not addr or addr < 0x10000 or n <= 0:
            return None
        try:
            return self.read(addr, n)
        except (IndexError, OSError, ValueError):
            return None


class ProcessMemory(Memory):
    """This process's own memory (the child that loaded the plugin)."""

    def read(self, addr: int, n: int) -> bytes:
        return C.string_at(addr, n)

    def write(self, addr: int, data: bytes) -> None:
        C.memmove(addr, data, len(data))

    def try_read(self, addr: int, n: int) -> Optional[bytes]:
        """Through ``ReadProcessMemory`` on Windows: an unmapped address is a failed call, never a fault."""
        if not addr or addr < 0x10000 or n <= 0:
            return None
        if sys.platform != "win32":                              # pragma: no cover - the child is Windows-only
            return Memory.try_read(self, addr, n)
        k32 = _kernel32()
        buf = C.create_string_buffer(n)
        got = C.c_size_t(0)
        if not k32.ReadProcessMemory(k32.GetCurrentProcess(), C.c_void_p(addr), buf, n, C.byref(got)) \
                or got.value != n:
            return None
        return buf.raw


_K32 = None


def _kernel32():
    global _K32
    if _K32 is None:
        from ctypes import wintypes as W
        k32 = C.WinDLL("kernel32", use_last_error=True)
        k32.ReadProcessMemory.argtypes = [W.HANDLE, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
        k32.ReadProcessMemory.restype = W.BOOL
        k32.GetCurrentProcess.restype = W.HANDLE
        _K32 = k32
    return _K32


class BufferMemory(Memory):
    """A ``bytearray`` mapped at ``base`` -- the tests' stand-in for a loaded plugin. Out-of-range access
    raises ``IndexError`` instead of reading someone else's memory."""

    def __init__(self, base: int, size: int) -> None:
        self.base = base
        self.buf = bytearray(size)

    def _off(self, addr: int, n: int) -> int:
        off = addr - self.base
        if off < 0 or off + n > len(self.buf):
            raise IndexError("address 0x%x+%d is outside the buffer at 0x%x" % (addr, n, self.base))
        return off

    def read(self, addr: int, n: int) -> bytes:
        off = self._off(addr, n)
        return bytes(self.buf[off:off + n])

    def write(self, addr: int, data: bytes) -> None:
        off = self._off(addr, len(data))
        self.buf[off:off + len(data)] = data


class PinError(RuntimeError):
    """The plugin is not a pinned build, or the loaded image is not the one its hash names."""


#: optional-header magic per arch (PE32 / PE32+)
_PE_MAGIC = {"x86": 0x10B, "x64": 0x20B}

#: the ``host`` pins the creature reads need (``sfxplugin.PINNED_BUILDS[...]["host"]``)
CREATURE_KEYS = ("rec_counter", "data_anchor", "arena_src", "arena_rebase", "psxctx", "psxctx_cursor",
                 "kseg0_sub", "kseg0_add", "region_ctx", "scratchpad")
#: the ``host`` pins the prop reads need on top of the creature's (the arena and the decoder)
PROP_KEYS = CREATURE_KEYS + ("effarr", "eff_count", "eff_stride", "eff_active", "eff_shade", "eff_drawoff",
                             "eff_slice", "data_parent_bone", "data_geom", "psxctx_view")
#: one tick's packet arena is never read past this many bytes (the measured maximum is 118,332, Leviathan)
ARENA_MAX = 4 << 20
#: an in-memory GEOM outside these bounds is not followed -- a stale slot can point anywhere. Measured: the
#: containers' GEOMs have up to 97 bones (Odin's creature) and a few meshes; the props the slots drew in the
#: nine G5 captures were all 1 bone / 1 mesh, at most 420 vertices
GEOM_MAX_BONES, GEOM_MAX_MESHES, GEOM_MAX_VERTS = 128, 64, 65535
#: ...and never more than this many vertex-pool bytes in one GEOM
GEOM_MAX_POOL = 1 << 20

Matrix = Tuple[Tuple[int, ...], Tuple[int, int, int]]


def psx_matrix(raw: bytes, off: int = 0) -> Matrix:
    """A 32-byte PSX ``MATRIX``: nine s16 fp12 words, two pad bytes, three s32 at +0x14."""
    return struct.unpack_from("<9h", raw, off), struct.unpack_from("<3i", raw, off + 0x14)


def pe_identity(mem: Memory, base: int, arch: str = "x64") -> dict:
    """``{machine, stamp, size_of_image}`` from the PE header of the module loaded at ``base``. A malformed
    header -- or one this arch's optional header does not describe -- is a :class:`PinError`, never a read
    past the header."""
    try:
        if mem.read(base, 2) != b"MZ":
            raise PinError("no MZ header at the plugin's base 0x%x" % base)
        e_lfanew = struct.unpack("<I", mem.read(base + 0x3C, 4))[0]
        if not 0x40 <= e_lfanew <= 0xF00:
            raise PinError("implausible e_lfanew 0x%x in the plugin's header" % e_lfanew)
        if mem.read(base + e_lfanew, 4) != b"PE\0\0":
            raise PinError("no PE signature at the plugin's base 0x%x + 0x%x" % (base, e_lfanew))
        machine, = struct.unpack("<H", mem.read(base + e_lfanew + 4, 2))
        stamp, = struct.unpack("<I", mem.read(base + e_lfanew + 8, 4))
        magic, = struct.unpack("<H", mem.read(base + e_lfanew + 24, 2))
        if magic != _PE_MAGIC.get(arch):
            raise PinError("the plugin's optional header magic 0x%x is not %s's" % (magic, arch))
        size_of_image, = struct.unpack("<I", mem.read(base + e_lfanew + 24 + 56, 4))   # optional header +56
    except (IndexError, OSError, struct.error) as e:
        raise PinError("could not read the plugin's PE header at 0x%x: %s" % (base, e)) from e
    return {"machine": machine, "stamp": stamp, "size_of_image": size_of_image}


class PinnedImage:
    """The loaded plugin at ``base``, checked against the pin its FILE hash names before any access.

    ``sha256`` is the hash of the DLL file this process loaded (the child computes it from the file
    itself, never trusting a parent's word). ``arch`` defaults to this Python's (the plugin must match it)."""

    def __init__(self, mem: Memory, base: int, sha256: str, arch: Optional[str] = None) -> None:
        self.mem = mem
        self.base = base
        self.sha256 = sha256
        self.arch = arch or ("x64" if struct.calcsize("P") == 8 else "x86")
        pin = sfxplugin.PINNED_BUILDS.get(sha256)
        if pin is None or pin["arch"] != self.arch:
            raise PinError("the plugin file %s... is not a pinned %s build (ff9mapkit/sfxplugin.py): its "
                           "offsets are unknown, so the host reads and writes nothing in it"
                           % (sha256[:16], self.arch))
        for key in ("view_matrix", "gte_h", "gte_ofx", "gte_ofy"):
            if key not in pin:
                raise PinError("the pinned %s build has no measured %r offset" % (self.arch, key))
        self.pin = pin
        #: whether this build's creature offsets (the drawn test, the anchor) are measured
        self.creature_pins = all(k in (pin.get("host") or {}) for k in CREATURE_KEYS)
        #: ...and its prop offsets (the eff slots, the GEOM address in a DATA block, the view word)
        self.prop_pins = all(k in (pin.get("host") or {}) for k in PROP_KEYS)
        self.check()

    def check(self) -> None:
        """The loaded image's PE identity must be the pin's -- re-run before every write."""
        got = pe_identity(self.mem, self.base, self.arch)
        want = {k: self.pin[k] for k in ("machine", "stamp", "size_of_image")}
        if got != want:
            raise PinError("the loaded plugin image is not the build its file hash names: %r != %r"
                           % (got, want))

    # ---- reads (the study host's per-frame columns, in its order and shapes)
    def _u8(self, addr):
        return self.mem.read(addr, 1)[0]

    def _ptr(self, addr):
        v = struct.unpack("<Q" if struct.calcsize("P") == 8 else "<I", self.mem.read(addr, struct.calcsize("P")))[0]
        return v or None

    def sample_row(self) -> dict:
        """The pinned per-frame columns, sampled after the prim walk and before ``SFX_UpdateCamera`` (where
        the s53 probe reads them in game): summon slot active flag, bones pointer present, node 0's
        translation ``t0``, the view matrix ``M`` (9 x s16 fp12 + 3 x s32), ``H``, ``OFX``, ``OFY``."""
        pin, b = self.pin, self.base
        rec = b + pin["summon_rec"]
        active = self._u8(rec + pin["summon_active"])
        sdata = self._ptr(rec)
        # the data block and the bone block are the PLUGIN's pointers: followed with try_read, so a stale one
        # is a None, never a fault (on readable memory the values are the study host's, byte for byte)
        bones = self._try_ptr(sdata + pin["data_bones"]) if sdata else None
        raw = self.mem.try_read(bones + 0x14, 12) if bones else None
        t0 = struct.unpack("<3i", raw) if raw else None
        vm = b + pin["view_matrix"]
        return {"active": active, "bones": bool(bones), "t0": t0,
                "M": struct.unpack("<9h", self.mem.read(vm, 18)) + struct.unpack("<3i", self.mem.read(vm + 0x14, 12)),
                "H": struct.unpack("<H", self.mem.read(b + pin["gte_h"], 2))[0],
                "OFX": struct.unpack("<h", self.mem.read(b + pin["gte_ofx"], 2))[0],
                "OFY": struct.unpack("<h", self.mem.read(b + pin["gte_ofy"], 2))[0]}

    # ---- the creature (viewing plan R3): where the plugin drew it, and whether it drew it this tick
    def _try_u(self, addr, fmt):
        raw = self.mem.try_read(addr, struct.calcsize(fmt))
        return struct.unpack(fmt, raw)[0] if raw else None

    def _try_ptr(self, addr):
        return self._try_u(addr, "<Q" if struct.calcsize("P") == 8 else "<I") or None

    def decode(self, enc: int) -> Optional[int]:
        """A PSX-encoded address (as the plugin stores packet pointers) -> a host address, the plugin's own
        inlined decoder: KSEG0 RAM, a region bank, or the scratchpad. None where it decodes to nothing."""
        if not enc:
            return None
        h, b = self.pin["host"], self.base
        hi = enc >> 24
        if hi == 0x80 and (enc & 0x0FFFFFFF) < 0x200000:
            sub, add = self._try_u(b + h["kseg0_sub"], "<I"), self._try_ptr(b + h["kseg0_add"])
            return add + ((enc - sub) & 0xFFFFFFFF) if (add and sub is not None) else None
        if hi != 0x80 and (enc & 0xC00000) == 0xC00000:
            bank = self._try_ptr(b + h["region_ctx"] + hi * 0x20 + 8)
            return bank + (enc & 0x3FFFFF) if bank else None
        off = (enc + 0xE0800000) & 0xFFFFFFFF
        return b + h["scratchpad"] + off if off <= 0x3FF else None

    def arena_start(self) -> Optional[int]:
        """Where this tick's packets start -- read BEFORE ``SFX_Update``, which re-bases the packet cursor
        onto ``[arena_src] + arena_rebase`` (the two arena halves swap after each tick)."""
        src = self._try_ptr(self.base + self.pin["host"]["arena_src"])
        return src + self.pin["host"]["arena_rebase"] if src else None

    def arena_cursor(self) -> Optional[int]:
        """The packet cursor after the walk: this tick's packets lie in ``[arena_start, arena_cursor)``."""
        h = self.pin["host"]
        ctx = self._try_ptr(self.base + h["psxctx"])
        enc = self._try_u(ctx + h["psxctx_cursor"], "<I") if ctx else None
        return self.decode(enc) if enc else None

    def sample_creature(self, bone_count: int, arena_start: Optional[int]) -> dict:
        """The summon record on this tick, read where :meth:`sample_row` is (after the walk):

        ``active`` / ``counter`` (``rec+0x54``) always; while the slot is active and holds its data block:
        the body-hide mask ``hide``, the ``anchor`` MATRIX (the flight), whether the bone pointer is set,
        whether it lies in THIS tick's packet arena half (``in_arena``: EVIDENCE, not proof, of a draw -- a
        block composed two ticks ago lies in the same half; ``summons.view.creature.drawn`` is the test --
        None when the arena could not be read), and the
        ``bone_count`` composed bone MATRIX es (``bones``, None if unreadable). Every pointer the plugin
        stored is followed with ``try_read``: a stale one is a None, never a fault."""
        pin, h, b = self.pin, self.pin["host"], self.base
        rec = b + pin["summon_rec"]
        out = {"active": self._u8(rec + pin["summon_active"]),
               "counter": self._try_u(rec + h["rec_counter"], "<H") or 0,
               "data": False, "hide": 0, "anchor": None, "bones_ptr": False, "in_arena": None, "bones": None}
        sdata = self._try_ptr(rec) if out["active"] else None
        if not sdata:
            return out
        out["data"] = True
        out["hide"] = self._try_u(sdata + pin["data_hide_mask"], "<I") or 0
        raw = self.mem.try_read(sdata + h["data_anchor"], 32)
        out["anchor"] = psx_matrix(raw) if raw else None
        bp = self._try_ptr(sdata + pin["data_bones"])
        if not bp:
            return out
        out["bones_ptr"] = True
        out["ptr"] = bp                                         # the stepper's stale test; never captured
        cur = self.arena_cursor()
        if arena_start and cur:
            out["in_arena"] = arena_start <= bp < cur
        if bone_count > 0:
            raw = self.mem.try_read(bp, 32 * bone_count)
            out["bones"] = [psx_matrix(raw, 32 * k) for k in range(bone_count)] if raw else None
        return out

    # ---- the props (viewing plan R5): this tick's packet arena, the eff slots, the GEOMs they draw
    def view_word(self) -> Optional[int]:
        """The u32 at ``[PsxCtx] + 0x14`` -- the view word s53 logs as its tamper check (one value across a
        cast means the M the host reads is the one the plugin projects with). Raw: never decoded."""
        h = self.pin["host"]
        ctx = self._try_ptr(self.base + h["psxctx"])
        return self._try_u(ctx + h["psxctx_view"], "<I") if ctx else None

    def arena_bytes(self, start: Optional[int], cursor: Optional[int]) -> Optional[bytes]:
        """This tick's packet arena ``[start, cursor)`` as bytes -- empty when the tick wrote nothing -- or
        None (bounds unknown, implausible, or unreadable)."""
        if not start or not cursor or not 0 <= cursor - start <= ARENA_MAX:
            return None
        return self.mem.try_read(start, cursor - start) if cursor > start else b""

    def _rel(self, geom: int, val: int) -> Optional[int]:
        """A GEOM's in-memory sub-block pointer: GEOM-relative below 1 MiB (as on disk), otherwise a PSX
        address the loader relocated it to; 0 is no pointer. The survey followed only the positions pointer
        this way (placement-flight mem_geom_probe.py:48-49); the nine G5 captures showed the
        vertices-per-bone pointer relocated the same way, on every live GEOM (818 pointers, none relative --
        the relative form is the on-disk one, kept for safety)."""
        if not val:
            return None
        return geom + val if val < 0x100000 else self.decode(val)

    def geom_record(self, enc: int) -> Optional[dict]:
        """The GEOM a slot draws, as it sits in memory: ``head`` (the 0x18-byte header, the bone table and
        the mesh descriptors -- pointer fields relocated, so a join to the container masks them), ``pool``
        (every mesh's vertex positions, 8 bytes each, in mesh order) and ``nv`` (vertices per mesh). The pool
        is what tells two GEOMs with the same header apart (twins), and what a rewrite would change. None
        when the address decodes to nothing or the header is implausible."""
        g = self.decode(enc)
        top = self.mem.try_read(g, 4) if g else None
        if not top:
            return None
        bc, mc = top[2], top[3]
        if not (1 <= bc <= GEOM_MAX_BONES and 1 <= mc <= GEOM_MAX_MESHES):
            return None
        desc0 = 0x18 + 4 * (bc - 1)
        head = self.mem.try_read(g, desc0 + 0x28 * mc)
        if head is None:
            return None
        pools, nv, total = [], [], 0
        for i in range(mc):
            d = desc0 + 0x28 * i
            vpb_p, pos_p = struct.unpack_from("<II", head, d + 0x14)
            va, pa = self._rel(g, vpb_p), self._rel(g, pos_p)
            vpb = self.mem.try_read(va, 2 * bc) if va else None
            if vpb is None:
                return None
            n = sum(struct.unpack("<%dH" % bc, vpb))
            total += 8 * n
            if n > GEOM_MAX_VERTS or total > GEOM_MAX_POOL:
                return None
            # a mesh with vertices but no readable pool is no GEOM record: never a pool shorter than its count
            pool = self.mem.try_read(pa, 8 * n) if n else b""
            if pool is None:
                return None
            pools.append(pool)
            nv.append(n)
        return {"enc": enc, "head": head, "pool": b"".join(pools), "nv": nv}

    def sample_effslots(self, arena_start: Optional[int], arena_cursor: Optional[int]) -> list:
        """Every ACTIVE eff slot on this tick, read where :meth:`sample_row` is (after the walk): its index,
        ``shade`` / ``drawoff`` / ``slice``, and from its DATA block the parent bone, the GEOM's encoded
        address ``enc``, the ``anchor`` MATRIX and the slot's last-draw matrix: ``m``, the 32 bytes where it
        points (None: unreadable), and ``m_off``, its offset in this tick's arena when it lies there.

        A block inside this tick's arena is NOT proof of a draw this tick: the two arena halves alternate, so
        a block composed two ticks ago lies in the same half (measured on the nine G5 captures: 8-71% of the
        in-arena last-draw matrices overlap a packet this tick returned -- stale). Both values are kept; the
        export accepts a block as this tick's only where it lies inside one of this tick's gaps. ``geom`` is
        :meth:`geom_record` of ``enc`` (None: unreadable). No address leaves this method."""
        h, b = self.pin["host"], self.base
        out = []
        for i in range(h["eff_count"]):
            slot = b + h["effarr"] + i * h["eff_stride"]
            if not self._u8(slot + h["eff_active"]):
                continue
            row = {"slot": i, "shade": self._try_u(slot + h["eff_shade"], "<H") or 0,
                   "drawoff": self._try_u(slot + h["eff_drawoff"], "<H") or 0,
                   "slice": self._try_u(slot + h["eff_slice"], "<H") or 0,
                   "data": False, "parent_bone": 0, "enc": 0, "anchor": None, "m_off": None, "m": None,
                   "geom": None}
            data = self._try_ptr(slot)
            if data:
                row["data"] = True
                row["parent_bone"] = self._try_u(data + h["data_parent_bone"], "<B") or 0
                row["enc"] = self._try_u(data + h["data_geom"], "<I") or 0
                raw = self.mem.try_read(data + h["data_anchor"], 32)
                row["anchor"] = psx_matrix(raw) if raw else None
                mp = self._try_ptr(data + self.pin["data_bones"])
                if mp:
                    raw = self.mem.try_read(mp, 32)
                    row["m"] = psx_matrix(raw) if raw else None
                    if arena_start and arena_cursor and arena_start <= mp and mp + 32 <= arena_cursor:
                        row["m_off"] = mp - arena_start
                row["geom"] = self.geom_record(row["enc"]) if row["enc"] else None
            out.append(row)
        return out

    # ---- the two writes
    def set_seed(self, roll: int) -> Optional[int]:
        """Put the effect programs' shared random generator at ROLL ``roll`` (``core.roll_seed``): call after
        ``SFX_InitBattle`` and before ``SFX_Play``. Roll 0 touches nothing (a fresh process). Returns the word
        as set, or None for roll 0."""
        if not roll:
            return None
        self.check()
        addr = self.base + self.pin["host"]["seed"]
        cur = struct.unpack("<I", self.mem.read(addr, 4))[0]
        word = core.roll_seed(roll, cur)
        self.mem.write(addr, struct.pack("<I", word))
        return word

    def hide_creature(self) -> bool:
        """Hide every mesh of the summoned creature: write all ones into the summon data's body-hide mask
        (the u32 the s58 drive writes its ``HideMask`` into; s58 writes only while the slot is active with
        bones, this writes whenever the record holds a data pointer). Call before each ``SFX_Update``.
        False, writing nothing, when the record holds no data pointer."""
        self.check()
        sdata = self._ptr(self.base + self.pin["summon_rec"])
        if not sdata:
            return False
        self.mem.write(sdata + self.pin["data_hide_mask"], b"\xff\xff\xff\xff")
        return True
