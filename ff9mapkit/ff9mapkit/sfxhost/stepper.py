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
import hashlib
import struct
from typing import Callable, List, Optional, Tuple

from . import core, memory, vramlog

__all__ = ["bind", "play", "arena_gaps"]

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


def arena_gaps(raw: Optional[bytes], spans: List[Tuple[int, int]]) -> bytes:
    """Every byte range of the tick's arena ``raw`` that no returned primitive covers, as packed
    ``<iI`` (offset, length) + bytes records in address order: the head before the first packet, the gaps
    between packets, the tail after the last. ``spans`` are the packets' ``(offset, size)``: one starting
    outside the arena is ignored (the gate G5a counts it); one crossing the arena's end covers to the end
    (its bytes are a packet's, never a gap's). The matrix blocks the draws wrote live here."""
    if raw is None:
        return b""
    out = bytearray()
    at = 0
    for off, size in sorted(s for s in spans if 0 <= s[0] < len(raw)):
        if off > at:
            out += struct.pack("<iI", at, off - at) + raw[at:off]
        at = max(at, min(off + size, len(raw)))
    if at < len(raw):
        out += struct.pack("<iI", at, len(raw) - at) + raw[at:]
    return bytes(out)


def play(dll, blob: bytes, effnum: int, *, image=None, mode: str = "rework", caster: str = "player",
         motion_frames: int = 1, max_frames: int = 8000, roll: int = 0, vram_fill: int = 0,
         request_fn: Callable = core.request_for, pre_update: Optional[Callable] = None,
         on_prim: Optional[Callable] = None, on_frame: Optional[Callable] = None,
         progress: Optional[Callable] = None, progress_every: int = 100,
         bone_count: Optional[int] = None, keep_prims: bool = False, props: bool = False) -> dict:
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
    packed ``<iH`` (otz, body length) + body records, in walk order.

    The prop opt-in ``props`` (viewing plan R5; needs a build with the prop pins, and keeps the primitives)
    adds, per row: ``arena`` -- this tick's arena start as an RVA (both halves are in the plugin image), the
    cursor's offset from it, and the view word read before the update and after the walk; ``prim_offs`` --
    each kept primitive's offset in the arena, packed ``<i`` in walk order (-1: the arena start was not
    read); ``gaps`` -- :func:`arena_gaps`, the bytes between the packets (the draws' matrix blocks);
    ``effslots`` -- ``PinnedImage.sample_effslots`` with each GEOM replaced by its index in the result's
    ``geoms`` (the distinct in-memory GEOMs); ``vram_sha`` -- the sha256 of the host's VRAM at the end of
    the tick. The run's VRAM writes come back in the result's ``vram_log`` (``vramlog.RecordingHost``)."""
    if roll and image is None:
        raise ValueError("a roll other than 0 needs the pinned plugin build (the seed word is an RVA)")
    if bone_count is not None and (image is None or not image.creature_pins):
        raise ValueError("the creature columns need a plugin build with the creature pins measured")
    if props and (image is None or not image.prop_pins):
        raise ValueError("the prop columns need a plugin build with the prop pins measured")
    keep_prims = keep_prims or props
    bind(dll)
    host = (vramlog.RecordingHost if props else core.Host)(mode=mode, motion_frames=motion_frames)
    rec = host if props else None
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
    if rec is not None:
        rec.phase = "play"
    dll.SFX_Play(effnum, C.addressof(bbuf), len(blob), C.addressof(rbuf))
    core.signal_start(dll, req)

    prims = core.PrimStats()
    rows = []
    frame = C.c_int32(0)
    ended = None
    last_ptr = None
    geoms, geom_index = [], {}                     # props: the distinct in-memory GEOMs, in first-seen order
    for n in range(max_frames):
        host.frame = n + 1                         # every logged frame is the plugin's frameIndex
        if rec is not None:
            rec.row, rec.phase = n, "update"
        if pre_update is not None:
            pre_update(n)
        arena0 = image.arena_start() if (bone_count is not None or props) else None   # BEFORE the update
        # the props record offsets from an arena start only when it lies inside the plugin image (both halves
        # do, on the pinned build): anything else is an unread start -- never an address out of the child
        pstart = arena0 if (props and arena0 and 0 <= arena0 - image.base < image.pin["size_of_image"]) else None
        view_pre = image.view_word() if props else None
        running = dll.SFX_Update(C.byref(frame))
        if rec is not None:
            rec.phase = "late"
        dll.SFX_LateUpdate()
        if rec is not None:
            rec.phase = "walk"
        count = 0
        kept = bytearray() if keep_prims else None
        offs = bytearray() if props else None
        spans = []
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
                if offs is not None:
                    off = ptr - pstart if pstart else -1
                    off = off if -(1 << 31) <= off < (1 << 31) else -1
                    offs += struct.pack("<i", off)
                    if off >= 0:
                        spans.append((off, 4 + len(body)))
                if on_prim is not None:
                    on_prim(frame.value, code, body, otz.value)
                if code == core.DR_MOVE and len(body) >= 16:
                    # SFXRender.DR_MOVE -> SFXMoveImage -> PSXTextureMgr.MoveImage writes the same
                    # originalVram a later STORE_IMAGE reads; a screen-area source is a screenshot.
                    _, w1, w2, w3 = struct.unpack_from("<4I", body)
                    rx, ry = w1 >> 16, C.c_int16(w1 & 0xFFFF).value
                    executed = not (rx < 320 and ry < 240)
                    if executed:
                        host.vram.move(rx, ry, w2 >> 16, w2 & 0xFFFF, w3 >> 16, w3 & 0xFFFF)
                    if rec is not None:
                        rec.walk_move(rx, ry, w2 >> 16, w2 & 0xFFFF, w3 >> 16, w3 & 0xFFFF, executed)
                count += 1
        row = {"n": n, "frame": frame.value, "prims": count}
        if image is not None:
            row.update(image.sample_row())
        if props:
            cursor = image.arena_cursor()
            # a cursor is used only within the arena's plausible extent (the bound arena_bytes applies): a stale
            # or foreign one is an unread cursor -- the tick then records no gaps and places no slot matrix. A
            # cursor AT the start is a tick that wrote nothing: an empty arena, not an unread one
            if not (pstart and cursor and 0 <= cursor - pstart <= memory.ARENA_MAX):
                cursor = None
            raw = image.arena_bytes(pstart, cursor)
            slots = image.sample_effslots(pstart, cursor)
            for s in slots:
                g = s.pop("geom")
                if g is not None:
                    key = (g["enc"], tuple(g["nv"]), hashlib.sha256(g["head"] + g["pool"]).digest())
                    if key not in geom_index:
                        geom_index[key] = len(geoms)
                        geoms.append(g)
                    s["geom"] = geom_index[key]
                else:
                    s["geom"] = None
            # addresses vary per process: the arena start travels as an RVA (checked above to lie in the
            # plugin image), everything else as an offset from it
            row["arena"] = {"start": pstart - image.base if pstart else None,
                            "cursor": cursor - pstart if cursor is not None else None,
                            "view_pre": view_pre, "view": image.view_word()}
            row["prim_offs"] = bytes(offs)
            row["gaps"] = arena_gaps(raw, spans)
            row["effslots"] = slots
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
        if rec is not None:
            rec.phase = "camera"
        up = dll.SFX_UpdateCamera(0)
        row["cam"] = bool(up)
        # the 13 floats the engine hands Unity's camera (Memoria SFX.cs): the view matrix + H the plugin will
        # project the NEXT frame with -- a self-check on the pinned columns (capture.f13_check)
        row["f13"] = struct.unpack("<13f", C.string_at(up, 52)) if up else None
        if rec is not None:                        # the tick's every write done: what the replay must reach
            row["vram_sha"] = hashlib.sha256(host.vram.mem).hexdigest()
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
    if rec is not None:                            # opt-in keys only: a default run's summary is the study's
        res["geoms"] = geoms
        res["vram_log"] = rec.log
    res["rows"] = rows
    return res
