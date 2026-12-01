r"""THE FRAME LOOP -- play one container through the loaded plugin, frame by frame, the study host's way.

This is ``studies/custom-summons/headless/sfx_host.py``'s ``run_in_process`` loop with three seams the
viewing export needs and the study host lacks, each defaulting to the study's behaviour so that a default
run is the calibrated run (``kit_host_parity.py`` holds the two equal):

* ``roll`` -- start the effect programs' shared random generator at roll N (0, the default, is a fresh
  process and touches nothing);
* ``vram_fill`` -- the halfword the host's VRAM model starts as (0, the study host's; Memoria's own
  ``RasterHost`` and the game start from ``0x00FF``);
* ``request_fn`` / ``pre_update`` / ``on_prim`` / ``on_frame`` -- the request builder and per-frame hooks
  (the particle rung's creature-hidden run writes the hide mask in ``pre_update``).

THE ORDER IS LOAD-BEARING and is the study's: ``SFX_InitSystem`` -> ``SFX_InitBattle`` -> (seed) ->
``SFX_Play`` -> start signal; then per frame ``SFX_Update`` -> ``SFX_LateUpdate`` -> the primitive walk
(executing VRAM ``DR_MOVE`` s) -> the pinned columns -> ``SFX_UpdateCamera``. The pinned columns are
sampled where the in-game s53 probe reads them: after the walk, before the camera update.

Runs only inside the child (``child.py``), which loaded the DLL; nothing here stages, hashes or launches.
"""
from __future__ import annotations

import ctypes as C
import struct
from typing import Callable, Optional

from . import core

__all__ = ["bind", "play"]

CALLBACK = C.CFUNCTYPE(C.c_int32, C.c_int32, C.c_int32, C.c_int32, C.c_int32, C.c_int32, C.c_void_p)


def bind(dll) -> None:
    """Declare the plugin exports' signatures (the DllImport block in Memoria's ``SFX.cs``)."""
    dll.SFX_InitSystem.argtypes = [CALLBACK]
    dll.SFX_InitBattle.argtypes = [C.c_void_p]
    dll.SFX_Play.argtypes = [C.c_int32, C.c_void_p, C.c_int32, C.c_void_p]
    dll.SFX_Update.argtypes = [C.POINTER(C.c_int32)]
    dll.SFX_Update.restype = C.c_bool
    dll.SFX_BeginRender.restype = C.c_bool
    dll.SFX_GetPrim.argtypes = [C.POINTER(C.c_int32)]
    dll.SFX_GetPrim.restype = C.c_void_p
    dll.SFX_UpdateCamera.argtypes = [C.c_int32]
    dll.SFX_UpdateCamera.restype = C.c_void_p


def play(dll, blob: bytes, effnum: int, *, image=None, mode: str = "rework", caster: str = "player",
         motion_frames: int = 1, max_frames: int = 8000, roll: int = 0, vram_fill: int = 0,
         request_fn: Callable = core.request_for, pre_update: Optional[Callable] = None,
         on_prim: Optional[Callable] = None, on_frame: Optional[Callable] = None,
         progress: Optional[Callable] = None, progress_every: int = 100,
         bone_count: Optional[int] = None, keep_prims: bool = False) -> dict:
    """Play ``blob`` (effect ``effnum``) through the loaded ``dll`` and return the study host's summary
    (``core.summarize``) plus ``caster`` / ``request_flgs`` / ``roll`` / ``seed_word`` / ``vram_fill``.

    ``image`` is a ``memory.PinnedImage`` over the loaded plugin, or None for an unpinned build (then the
    pinned columns are absent, as in the study, and a roll other than 0 is refused). ``pre_update(n)`` runs
    before each ``SFX_Update``; ``on_prim(frame, code, body, otz)`` for each primitive; ``on_frame(row)``
    after each frame's row is complete; ``progress(frame_index)`` every ``progress_every`` frames.

    The viewing export's two opt-ins, both off by default (a default run is the study's): ``bone_count``
    (an int, the creature GEOM's bone count; 0 = the slot state alone) adds ``row["summon"]``
    (``PinnedImage.sample_creature``, needs a build with the creature pins), reading this tick's arena
    start before ``SFX_Update``; ``keep_prims`` adds ``row["prim_records"]``, the frame's primitives as
    packed ``<iH`` (otz, body length) + body records, in walk order."""
    if roll and image is None:
        raise ValueError("a roll other than 0 needs the pinned plugin build (the seed word is an RVA)")
    if bone_count is not None and (image is None or not image.creature_pins):
        raise ValueError("the creature columns need a plugin build with the creature pins measured")
    bind(dll)
    host = core.Host(mode=mode, motion_frames=motion_frames)
    if vram_fill:
        host.vram.mem[:] = struct.pack("<H", vram_fill & 0xFFFF) * (len(host.vram.mem) // 2)
    cb = CALLBACK(host.callback)
    dll.SFX_InitSystem(cb)
    param = core.build_init_param()
    pbuf = (C.c_ubyte * len(param)).from_buffer(param)
    dll.SFX_InitBattle(C.addressof(pbuf))
    seed_word = image.set_seed(roll) if image is not None else None
    req = request_fn(mode, caster)
    rbuf = (C.c_ubyte * len(req)).from_buffer(req)
    bbuf = (C.c_ubyte * len(blob)).from_buffer_copy(blob)
    dll.SFX_Play(effnum, C.addressof(bbuf), len(blob), C.addressof(rbuf))
    core.signal_start(dll, req)

    prims = core.PrimStats()
    rows = []
    frame = C.c_int32(0)
    ended = None
    last_ptr = None
    for n in range(max_frames):
        host.frame = n + 1                         # every logged frame is the plugin's frameIndex
        if pre_update is not None:
            pre_update(n)
        arena0 = image.arena_start() if bone_count is not None else None    # BEFORE the update re-bases it
        running = dll.SFX_Update(C.byref(frame))
        dll.SFX_LateUpdate()
        count = 0
        kept = bytearray() if keep_prims else None
        if dll.SFX_BeginRender():
            while True:
                otz = C.c_int32(0)
                ptr = dll.SFX_GetPrim(C.byref(otz))
                if not ptr:
                    break
                ln = C.c_ubyte.from_address(ptr + 3).value
                code = C.c_ubyte.from_address(ptr + 7).value
                body = C.string_at(ptr + 4, ln * 4)
                prims.add(frame.value, code, body, otz.value)
                if kept is not None:
                    kept += struct.pack("<iH", otz.value, len(body)) + body
                if on_prim is not None:
                    on_prim(frame.value, code, body, otz.value)
                if code == core.DR_MOVE and len(body) >= 16:
                    # SFXRender.DR_MOVE -> SFXMoveImage -> PSXTextureMgr.MoveImage writes the same
                    # originalVram a later STORE_IMAGE reads; a screen-area source is a screenshot.
                    _, w1, w2, w3 = struct.unpack_from("<4I", body)
                    rx, ry = w1 >> 16, C.c_int16(w1 & 0xFFFF).value
                    if not (rx < 320 and ry < 240):
                        host.vram.move(rx, ry, w2 >> 16, w2 & 0xFFFF, w3 >> 16, w3 & 0xFFFF)
                count += 1
        row = {"n": n, "frame": frame.value, "prims": count}
        if image is not None:
            row.update(image.sample_row())
        if bone_count is not None:
            s = image.sample_creature(bone_count, arena0)
            ptr = s.pop("ptr", None)                    # an address: varies per process, so never kept
            # raw EVIDENCE for the drawn test, not the test (summons.view.creature.drawn): whether the block's
            # address changed since the last tick. A block composed two ticks ago can sit inside THIS tick's
            # range (the arena halves alternate), and a redraw can land at the previous block's address --
            # the motion counter, recorded beside it, catches some of those (Ark f786)
            s["moved"] = bool(ptr) and ptr != last_ptr
            s["arena_off"] = ptr - arena0 if (ptr and arena0 and s.get("in_arena")) else None
            last_ptr = ptr
            row["summon"] = s
        if kept is not None:
            row["prim_records"] = bytes(kept)
        up = dll.SFX_UpdateCamera(0)
        row["cam"] = bool(up)
        # the 13 floats the engine hands Unity's camera (Memoria SFX.cs): the view matrix + H the plugin will
        # project the NEXT frame with -- a self-check on the pinned columns (capture.f13_check)
        row["f13"] = struct.unpack("<13f", C.string_at(up, 52)) if up else None
        if on_frame is not None:
            on_frame(row)
        rows.append(row)
        host.tick()
        if progress is not None and frame.value % progress_every == 0:
            progress(frame.value)
        if not running:
            ended = n
            break

    res = core.summarize(effnum, blob, rows, prims, host, ended, image is not None, motion_frames)
    res.update(caster=caster, request_flgs=struct.unpack_from("<H", req, core.REQ_FLGS_OFF)[0],
               roll=roll, seed_word=seed_word, vram_fill=vram_fill)
    res["rows"] = rows
    return res
