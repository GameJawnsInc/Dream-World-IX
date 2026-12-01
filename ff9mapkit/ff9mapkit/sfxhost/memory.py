r"""THE PLUGIN'S MEMORY -- every pinned read and the only two writes, behind one seam and one check.

The headless host reads the user's own ``FF9SpecialEffectPlugin.dll`` at fixed offsets (the summon slot,
the GTE camera) and may write exactly two words into it:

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
from typing import Optional

from .. import sfxplugin
from . import core

__all__ = ["Memory", "ProcessMemory", "BufferMemory", "PinError", "PinnedImage", "pe_identity"]


class Memory:
    """Read/write raw bytes at absolute addresses."""

    def read(self, addr: int, n: int) -> bytes:                  # pragma: no cover - interface
        raise NotImplementedError

    def write(self, addr: int, data: bytes) -> None:             # pragma: no cover - interface
        raise NotImplementedError


class ProcessMemory(Memory):
    """This process's own memory (the child that loaded the plugin)."""

    def read(self, addr: int, n: int) -> bytes:
        return C.string_at(addr, n)

    def write(self, addr: int, data: bytes) -> None:
        C.memmove(addr, data, len(data))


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
        bones = self._ptr(sdata + pin["data_bones"]) if sdata else None
        t0 = struct.unpack("<3i", self.mem.read(bones + 0x14, 12)) if bones else None
        vm = b + pin["view_matrix"]
        return {"active": active, "bones": bool(bones), "t0": t0,
                "M": struct.unpack("<9h", self.mem.read(vm, 18)) + struct.unpack("<3i", self.mem.read(vm + 0x14, 12)),
                "H": struct.unpack("<H", self.mem.read(b + pin["gte_h"], 2))[0],
                "OFX": struct.unpack("<h", self.mem.read(b + pin["gte_ofx"], 2))[0],
                "OFY": struct.unpack("<h", self.mem.read(b + pin["gte_ofy"], 2))[0]}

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
