"""The kit's headless effect host (``ff9mapkit.sfxhost``), without the plugin, the install or a container.

* the carried core (``sfxhost.core``) -- ported from ``studies/custom-summons/headless/test_sfx_host.py``,
  plus a fence that the carry is still the study's text;
* the memory seam and the pin check (``sfxhost.memory``) on a fake module image in a buffer;
* the frame loop (``sfxhost.stepper``) driving a FAKE plugin: call order, the per-frame reads, the seed and
  hide writes, the summary;
* the child launcher (``sfxhost.child``) with stub children: every verdict, progress relay, stdin delivery,
  the import pin, and (Windows) the kill-on-close job.

The real-DLL proofs are ``studies/custom-summons/headless/kit_host_parity.py`` (never pytest).
"""
from __future__ import annotations

import ctypes as C
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import pytest

from ff9mapkit import sfxplugin
from ff9mapkit.sfxhost import child as K
from ff9mapkit.sfxhost import core as H
from ff9mapkit.sfxhost import memory as M
from ff9mapkit.sfxhost import stepper as S

X64_SHA = next(iter(sfxplugin.pinned_for("x64")))
X64 = sfxplugin.PINNED_BUILDS[X64_SHA]
STUDY = Path(__file__).resolve().parents[2] / "studies" / "custom-summons" / "headless" / "sfx_host.py"


def buf(n: int, fill: int = 0xAB):
    b = (C.c_ubyte * n)(*([fill] * n))
    return b, C.addressof(b)


def code(c: int, btl: int = 0) -> int:
    return (c << 24) | btl


# =========================================================== the carry is the study's text
def _study_spans():
    lines = STUDY.read_text(encoding="utf-8").splitlines()

    def span(first, stop):
        i = next(k for k, ln in enumerate(lines) if ln.startswith(first))
        j = next(k for k, ln in enumerate(lines) if k > i and ln.startswith(stop))
        out = lines[i:j]
        while out and not out[-1].strip():
            out = out[:-1]
        return out
    return [span("#: A node translation beyond this is recycled-arena garbage", "def set_roll("),
            span("# ============================================================== VRAM",
                 "# ============================================================== staging"),
            span("def h_changes(", "def load_container(")]


@pytest.mark.skipif(not STUDY.is_file(), reason="installed-package layout: the study host is not here")
def test_the_core_is_still_a_verbatim_carry_of_the_study_host():
    """Both ways: everything below core.py's import block IS the study's three spans, nothing more and
    nothing less. If the study host changes, re-carry (``studies/custom-summons/headless/carry_kit_core.py``)
    and re-run its parity board -- the calibrated instrument is the study's."""
    core_text = Path(H.__file__).read_text(encoding="utf-8")
    imports_end = "from typing import Dict, List, Optional, Sequence, Tuple\n"
    assert core_text.count(imports_end) == 1
    header, body = core_text.split(imports_end)
    assert "\ndef " not in header and "\nclass " not in header       # nothing defined above the carry
    want = "\n\n\n".join("\n".join(b) for b in _study_spans()) + "\n"
    assert body.lstrip("\n") == want, "sfxhost/core.py is not the study's spans: re-run carry_kit_core.py"


def test_the_carried_seed_rva_is_the_pinned_builds():
    """The kit writes the seed through the pin table; the carried constant is the study's calibration of
    the same word. A recalibration must move both."""
    assert H.SEED_RVA == X64["host"]["seed"]


# =========================================================== the plugin's structs (ported)
def test_init_param_is_the_debug_room_recipe():
    p = H.build_init_param()
    assert len(p) == H.INIT_PARAM_BUF
    for i in range(8):
        off = H.INIT_ACTORS_OFF + 32 * i
        assert struct.unpack_from("<H", p, off + 20)[0] == 1 << i
        assert p[off] == (1 if i < 4 else 0) and p[off + 1] == i


def flgs(req) -> int:
    return struct.unpack_from("<H", req, H.REQ_FLGS_OFF)[0]


def test_the_rework_request_skips_the_programs_own_channel_and_the_legacy_one_does_not():
    assert H.REQ_FLGS_OFF == 14 * 4 + 4 + 8 and H.REQ_FLGS_OFF + 4 == H.REQ_SIZE
    assert flgs(H.request_for("rework")) == H.REQ_SKIP_CHANNEL == 1
    assert flgs(H.request_for("legacy")) == 0
    r = H.request_for("rework", "enemy")
    assert struct.unpack_from("<H", r, 0)[0] == 16 and struct.unpack_from("<H", r, H.REQ_TRG0_OFF)[0] == 1
    with pytest.raises(ValueError):
        H.request_for("rework", "nobody")


class _Export:
    def __init__(self, calls, ret=0):
        self.calls, self.ret = calls, ret

    def __call__(self, *a):
        self.calls.append(a)
        return self.ret


def test_the_start_signal_goes_only_with_the_skip_channel_bit():
    class D:
        pass
    d = D()
    d.calls = []
    d.SFX_SendIntData = _Export(d.calls)
    H.signal_start(d, H.request_for("rework", "enemy"))
    assert d.calls == [(9, 0, 0, 0)]
    d.calls.clear()
    H.signal_start(d, H.request_for("legacy"))
    assert d.calls == []


def test_vram_round_trip_clips_and_moves():
    v = H.Vram()
    data = bytes(range(16)) * 2
    v.load(1020, 510, 4, 4, data)
    got = v.store(1020, 510, 4, 4)
    assert got[:16] == data[:16] and got[16:] == b"\0" * 16
    v.load(0, 0, 2, 2, b"\x01\x00\x02\x00\x03\x00\x04\x00")
    v.move(0, 0, 2, 2, 10, 10)
    assert v.store(10, 10, 2, 2) == b"\x01\x00\x02\x00\x03\x00\x04\x00"


def test_rework_answers_and_no_op_sets():
    h = H.Host()
    assert [h.callback(code(c, 1), 7 if c == 13 else 0, 0, 0, 0, None) for c in (9, 10, 13, 15)] == [1, 1, 7, 1]
    b, p = buf(6, 0)
    struct.pack_into("<3h", b, 0, 100, 200, 300)
    assert h.callback(code(2, 1), 0, 0, 0, 0, p) == 0
    out, q = buf(6)
    h.callback(code(1, 1), 0, 0, 0, 0, q)
    assert struct.unpack("<3h", bytes(out)) == (0, 0, 0)


def test_get_position_and_size_write_exactly_their_width():
    h = H.Host()
    h.actors[1].pos = [5, -6, 7]
    b, p = buf(10)
    h.callback(code(1, 1), 2, 0, 0, 0, p)
    assert struct.unpack_from("<h", b, 0)[0] == 5 and struct.unpack_from("<h", b, 4)[0] == 7
    assert bytes(b)[2:4] == b"\xab\xab" and bytes(b)[6:] == b"\xab" * 4
    b, p = buf(16)
    h.callback(code(5, 2), 0, 0, 0, 0, p)
    assert struct.unpack_from("<3i", b) == (4096, 4096, 4096) and bytes(b)[12:] == b"\xab" * 4


def test_bone_stance_modes():
    h = H.Host()
    h.actors[16].pos = [10, -20, 30]
    b, p = buf(40)
    h.callback(code(14, 16), 2, 3, 0, 0, p)
    r = struct.unpack_from("<9hh3i", b)
    assert r[:9] == (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096) and r[10:] == (10, -20, 30)
    assert bytes(b)[32:] == b"\xab" * 8
    assert h.callback(code(14, 16), 1, 0, 0, 0, buf(8)[1]) == -20


def test_vram_traffic_through_the_callback_and_never_raising():
    h = H.Host()
    src, sp = buf(8, 0)
    C.memmove(sp, b"\x11\x00\x22\x00\x33\x00\x44\x00", 8)
    h.callback(code(100), 64, 32, 2, 2, sp)
    out, op = buf(8, 0)
    h.callback(code(101), 64, 32, 2, 2, op)
    assert bytes(out) == b"\x11\x00\x22\x00\x33\x00\x44\x00"
    rect, rp = buf(8, 0)
    struct.pack_into("<4h", rect, 0, 64, 32, 2, 2)
    h.callback(code(102), 128, 0, 0, 0, rp)
    assert h.vram.store(128, 0, 2, 2) == b"\x11\x00\x22\x00\x33\x00\x44\x00"

    class Broken(H.Host):
        def _dispatch(self, *a):
            raise ValueError("boom")
    br = Broken()
    assert br.callback(code(1, 1), 0, 0, 0, 0, None) == 0 and "boom" in br.errors[0]


def test_legacy_is_stateful():
    h = H.Host(mode="legacy", motion_frames=5)
    b, p = buf(6, 0)
    struct.pack_into("<3h", b, 0, 1, 2, 3)
    h.callback(code(2, 1), 0, 0, 0, 0, p)
    out, q = buf(6)
    h.callback(code(1, 1), 0, 0, 0, 0, q)
    assert struct.unpack("<3h", bytes(out)) == (1, 2, 3)
    h.callback(code(13, 1), 9, 0, 0, 0, None)
    assert h.callback(code(13, 1), 0, 0, 0, 0, None) == 9
    h.tick()
    h.tick()
    assert h.callback(code(10, 1), 0, 0, 0, 0, None) == 2


def xy(x, y):
    return (y & 0xFFFF) << 16 | (x & 0xFFFF)


def uv(u, v):
    return v << 8 | u


def _ft3(tpage, clut, uvs, xys):
    c = H.POLY_FT3
    w = [0x00808080 | (c << 24), xys[0], uvs[0] | clut << 16, xys[1], uvs[1] | tpage << 16, xys[2], uvs[2]]
    return c, struct.pack("<7I", *w)


def test_prim_decoding_cells_and_stream_hash():
    assert H.tpage_fields(0x0BB) == (704, 256, 1, 8)
    assert H.sampled_rect(0x0BA, 0, 255, 0, 127)[:4] == (640, 256, 767, 383)
    s = H.PrimStats()
    c, body = _ft3(0x0BB, (247 << 6), [uv(0, 0), uv(127, 0), uv(0, 127)], [xy(10, 10), xy(50, 10), xy(10, 50)])
    s.add(100, c, body, 0)
    assert set(s.sampled_cells()) == {"x704_y256@8"}
    a, b = H.PrimStats(), H.PrimStats()
    _, y = _ft3(0x0BB, 0, [uv(1, 0)] * 3, [xy(0, 0)] * 3)
    a.add(1, c, body, 0)
    a.add(1, c, y, 0)
    b.add(1, c, y, 0)
    b.add(1, c, body, 0)
    assert a.sha.hexdigest() != b.sha.hexdigest()


def test_h_changes_creature_window_classify_and_the_dice():
    rows = [{"n": i, "frame": i + 1, "H": h, "active": a, "bones": a, "t0": (0, 0, t)}
            for i, (h, a, t) in enumerate([(300, 0, 0), (300, 1, 5), (256, 1, 5), (256, 1, 1 << 25), (415, 0, 0)])]
    assert H.h_changes(rows) == [(3, 256), (5, 415)]
    assert H.creature_window(rows) == (2, 3, 2)
    assert H.classify(0, "", False, True) == "ok" and H.classify(None, "", True, False) == "timeout"
    assert H.classify(3, "Assertion failed: x", False, False) == "assert"
    assert H.classify(3221225477, "", False, False) == "crash" and H.classify(1, "Tb", False, False) == "error"
    assert H.roll_seed(0) == 0 and H.roll_seed(0, 77) == 77
    seeds = [H.roll_seed(r) for r in range(1, 16)]
    assert len(set(seeds)) == 15 and 0 not in seeds


# =========================================================== memory: a fake module image in a buffer
BASE = 0x7FF6_0000_0000
SIZE = 0x330000                                   # past every pinned RVA (seed 0x3231DC is the highest)
E_LFANEW = 0x80


class LogMem(M.BufferMemory):
    def __init__(self, *a, log=None):
        super().__init__(*a)
        self.log = log if log is not None else []

    def write(self, addr, data):
        self.log.append(("write", addr - self.base, bytes(data)))
        super().write(addr, data)


def fake_image(pin=X64, *, stamp=None, machine=None, size_of_image=None, magic=0x20B, e_lfanew=E_LFANEW,
               log=None, size=SIZE):
    m = LogMem(BASE, size, log=log)
    m.buf[0:2] = b"MZ"
    struct.pack_into("<I", m.buf, 0x3C, e_lfanew)
    if e_lfanew + 0x80 < SIZE:
        m.buf[e_lfanew:e_lfanew + 4] = b"PE\0\0"
        struct.pack_into("<H", m.buf, e_lfanew + 4, pin["machine"] if machine is None else machine)
        struct.pack_into("<I", m.buf, e_lfanew + 8, pin["stamp"] if stamp is None else stamp)
        struct.pack_into("<H", m.buf, e_lfanew + 24, magic)
        struct.pack_into("<I", m.buf, e_lfanew + 24 + 56,
                         pin["size_of_image"] if size_of_image is None else size_of_image)
    return m


SDATA, BONES = 0x300000, 0x301000                 # where the fake summon data + bone array live (RVAs)


def arm_summon(m, *, active=1, t0=(10, -20, 30)):
    rec = X64["summon_rec"]
    struct.pack_into("<Q", m.buf, rec, BASE + SDATA)
    m.buf[rec + X64["summon_active"]] = active
    struct.pack_into("<Q", m.buf, SDATA + X64["data_bones"], BASE + BONES)
    struct.pack_into("<3i", m.buf, BONES + 0x14, *t0)


def set_camera(m, *, mat=(4096, 0, 0, 0, 4096, 0, 0, 0, 4096), t=(1, 2, 3), h=300, ofx=160, ofy=120):
    vm = X64["view_matrix"]
    struct.pack_into("<9h", m.buf, vm, *mat)
    struct.pack_into("<3i", m.buf, vm + 0x14, *t)
    struct.pack_into("<H", m.buf, X64["gte_h"], h)
    struct.pack_into("<h", m.buf, X64["gte_ofx"], ofx)
    struct.pack_into("<h", m.buf, X64["gte_ofy"], ofy)


def test_a_pinned_image_reads_the_study_hosts_columns():
    m = fake_image()
    arm_summon(m)
    set_camera(m, h=415)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    row = img.sample_row()
    assert list(row) == ["active", "bones", "t0", "M", "H", "OFX", "OFY"]
    assert row["active"] == 1 and row["bones"] is True and row["t0"] == (10, -20, 30)
    assert row["M"] == (4096, 0, 0, 0, 4096, 0, 0, 0, 4096, 1, 2, 3) and row["H"] == 415
    assert (row["OFX"], row["OFY"]) == (160, 120)
    struct.pack_into("<Q", m.buf, X64["summon_rec"], 0)            # no summon this frame
    row = img.sample_row()
    assert row["bones"] is False and row["t0"] is None


@pytest.mark.parametrize("break_it", ["stamp", "machine", "size", "magic", "lfanew", "mz", "sha", "arch"])
def test_a_mismatched_image_is_refused_and_left_untouched(break_it):
    m = fake_image(stamp=X64["stamp"] + 1 if break_it == "stamp" else None,
                   machine=X64["machine"] ^ 1 if break_it == "machine" else None,
                   size_of_image=X64["size_of_image"] + 0x1000 if break_it == "size" else None,
                   magic=0x10B if break_it == "magic" else 0x20B,
                   e_lfanew=0x2000 if break_it == "lfanew" else E_LFANEW)
    if break_it == "mz":
        m.buf[0:2] = b"XX"
    before = bytes(m.buf)
    sha = "0" * 64 if break_it == "sha" else X64_SHA
    with pytest.raises(M.PinError):
        M.PinnedImage(m, BASE, sha, arch="x86" if break_it == "arch" else "x64")
    assert bytes(m.buf) == before and m.log == []


def test_the_seed_write_is_the_roll_and_only_the_seed_word():
    m = fake_image()
    seed = X64["host"]["seed"]
    struct.pack_into("<I", m.buf, seed, 1234)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    assert img.set_seed(0) is None and m.log == []                  # roll 0 = a fresh process: no write
    before = bytearray(m.buf)
    assert img.set_seed(3) == H.roll_seed(3, 1234)
    assert m.log == [("write", seed, struct.pack("<I", H.roll_seed(3, 1234)))]
    before[seed:seed + 4] = struct.pack("<I", H.roll_seed(3, 1234))
    assert bytes(m.buf) == bytes(before)


def test_the_hide_write_targets_the_live_summon_record_only():
    m = fake_image()
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    assert img.hide_creature() is False and m.log == []             # no record live: nothing written
    arm_summon(m)
    m.log.clear()
    assert img.hide_creature() is True
    assert m.log == [("write", SDATA + X64["data_hide_mask"], b"\xff\xff\xff\xff")]


@pytest.mark.parametrize("write", ["seed", "hide"])
def test_a_write_rechecks_the_image_first(write):
    m = fake_image()
    arm_summon(m)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    struct.pack_into("<I", m.buf, E_LFANEW + 8, X64["stamp"] ^ 1)  # the module under it changed
    with pytest.raises(M.PinError):
        img.set_seed(5) if write == "seed" else img.hide_creature()
    assert m.log == []


def test_a_header_past_the_mapping_is_a_pin_error_not_a_crash():
    m = fake_image()
    struct.pack_into("<I", m.buf, 0x3C, 0x80)
    m.buf = m.buf[:0x90]                                            # the image ends inside the header
    with pytest.raises(M.PinError):
        M.PinnedImage(m, BASE, X64_SHA, arch="x64")


# =========================================================== the creature reads (viewing plan R3)
BIG = 0x630000                                    # past the decoder's pins (kseg0 0x5789D8)
HOST = X64["host"]
RAM = 0x400000                                    # where the fake's KSEG0 RAM maps (RVA)
HALF = (0x410000, 0x418000)                       # the two packet-arena halves' sources (RVAs)
CTX = 0x420000


def _psx(rva):
    """The KSEG0-encoded PSX address of a fake RAM RVA."""
    return 0x80000000 + (rva - RAM)


def arm_creature(m, *, half=0, bones_at=0x100, cursor=0x800, counter=77, hide=5,
                 anchor=((2048, 0, 0, 0, 2048, 0, 0, 0, 2048), (5, 6, 7)), blocks=3):
    """A live summon whose bone block sits ``bones_at`` into arena half ``half`` (cursor ``cursor`` in)."""
    arm_summon(m)
    struct.pack_into("<I", m.buf, HOST["kseg0_sub"], 0x80000000)
    struct.pack_into("<Q", m.buf, HOST["kseg0_add"], BASE + RAM)
    start = HALF[half] + HOST["arena_rebase"]
    struct.pack_into("<Q", m.buf, HOST["arena_src"], BASE + HALF[half])
    struct.pack_into("<Q", m.buf, HOST["psxctx"], BASE + CTX)
    struct.pack_into("<I", m.buf, CTX + HOST["psxctx_cursor"], _psx(start + cursor))
    struct.pack_into("<H", m.buf, X64["summon_rec"] + HOST["rec_counter"], counter)
    struct.pack_into("<I", m.buf, SDATA + X64["data_hide_mask"], hide)
    struct.pack_into("<9h", m.buf, SDATA + HOST["data_anchor"], *anchor[0])
    struct.pack_into("<3i", m.buf, SDATA + HOST["data_anchor"] + 0x14, *anchor[1])
    struct.pack_into("<Q", m.buf, SDATA + X64["data_bones"], BASE + start + bones_at)
    for k in range(blocks):
        struct.pack_into("<9h", m.buf, start + bones_at + 32 * k, *[k + 1] * 9)
        struct.pack_into("<3i", m.buf, start + bones_at + 32 * k + 0x14, k, -k, 100 * k)
    return BASE + start


def test_the_creature_reads_its_record_its_bones_and_whether_this_tick_drew_them():
    m = fake_image(size=BIG)
    start = arm_creature(m)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    assert img.creature_pins
    assert img.arena_start() == start and img.arena_cursor() == start + 0x800
    s = img.sample_creature(3, img.arena_start())
    assert (s["active"], s["counter"], s["hide"], s["data"], s["bones_ptr"]) == (1, 77, 5, True, True)
    assert s["anchor"] == ((2048, 0, 0, 0, 2048, 0, 0, 0, 2048), (5, 6, 7))
    assert s["in_arena"] is True and s["ptr"] == start + 0x100
    assert s["bones"] == [((k + 1,) * 9, (k, -k, 100 * k)) for k in range(3)]
    # a block in the OTHER half (composed on another tick) is not in this tick's arena
    assert img.sample_creature(3, start + 0x200)["in_arena"] is False
    # no arena start (unread) -> unknown, never a guess
    assert img.sample_creature(3, None)["in_arena"] is None
    # a stale pointer into unmapped memory is a None block, not a fault
    struct.pack_into("<Q", m.buf, SDATA + X64["data_bones"], 0x10)
    s = img.sample_creature(3, start)
    assert s["bones"] is None and s["bones_ptr"] is True
    # ...and the study host's own columns, read first every tick, follow the same pointer without faulting
    row = img.sample_row()
    assert row["bones"] is True and row["t0"] is None
    # an inactive slot: nothing behind it is followed
    m.buf[X64["summon_rec"] + X64["summon_active"]] = 0
    s = img.sample_creature(3, start)
    assert (s["active"], s["data"], s["anchor"], s["bones"]) == (0, False, None, None) and "ptr" not in s


def test_the_decoder_follows_kseg0_a_region_bank_and_the_scratchpad():
    m = fake_image(size=BIG)
    arm_creature(m)
    struct.pack_into("<Q", m.buf, HOST["region_ctx"] + 0x1F * 0x20 + 8, BASE + 0x500000)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    assert img.decode(_psx(RAM + 0x1234)) == BASE + RAM + 0x1234                 # KSEG0 RAM
    assert img.decode(0x1FC00010) == BASE + 0x500000 + 0x000010                   # region bank 0x1F
    assert img.decode(0x1F800010) == BASE + HOST["scratchpad"] + 0x10            # the scratchpad copy
    assert img.decode(0x1F000010) is None and img.decode(0) is None              # decodes to nothing
    assert img.decode(0x2EC00000) is None                                         # an unmapped bank


def test_a_build_without_the_creature_pins_cannot_read_the_creature(monkeypatch):
    sha = "f" * 64
    monkeypatch.setitem(sfxplugin.PINNED_BUILDS, sha, dict(X64, host={"seed": X64["host"]["seed"]}))
    img = M.PinnedImage(fake_image(), BASE, sha, arch="x64")
    assert img.creature_pins is False
    with pytest.raises(ValueError, match="creature pins"):
        S.play(FakePlugin(fake_image(), frames=1), b"x", 1, image=img, bone_count=3)


# =========================================================== the frame loop on a fake plugin
class FakePlugin:
    """Python stand-ins for the plugin's exports. Frames 1..n emit two FT3 prims and a DR_MOVE on frame 2;
    H changes 300 -> 256 on frame 3; the creature is live on frames 2-3.

    The pinned columns hold their TRUE value only between the primitive walk and ``SFX_UpdateCamera``
    (where the study host and the in-game s53 probe read them): ``SFX_Update`` leaves a sentinel (H 111, no
    summon), ``SFX_BeginRender`` writes the real frame, ``SFX_UpdateCamera`` overwrites it (H 999, no
    summon). A read anywhere else in the frame changes the rows."""

    def __init__(self, mem, frames=4, log=None):
        self.mem, self.frames, self.log = mem, frames, log if log is not None else []
        self.n = 0
        self.cb = None
        self._prims = []
        self._keep = []
        for name in ("SFX_InitSystem", "SFX_InitBattle", "SFX_Play", "SFX_Update", "SFX_LateUpdate",
                     "SFX_BeginRender", "SFX_GetPrim", "SFX_UpdateCamera", "SFX_SendIntData"):
            setattr(self, name, self._export(name))

    def _export(self, name):
        impl = getattr(self, "_" + name)

        def f(*a):
            self.log.append(name)
            return impl(*a)
        return f

    def _SFX_InitSystem(self, cb):
        self.cb = cb

    def _SFX_InitBattle(self, p):
        return 0

    def _SFX_Play(self, effnum, blob_p, n, req_p):
        self.play_args = (effnum, C.string_at(blob_p, n), C.string_at(req_p, 72))
        for (x, y), fill in (((704, 256), 0x11), ((0, 0), 0x22)):  # two LOAD_IMAGEs during Play
            src, sp = buf(4, fill)
            self._keep.append(src)
            self.cb(code(100), x, y, 2, 1, sp)

    def _SFX_SendIntData(self, *a):
        return 0

    def _sentinel(self, h):
        struct.pack_into("<Q", self.mem.buf, X64["summon_rec"], 0)
        set_camera(self.mem, h=h)

    def _SFX_Update(self, frame_ref):
        self.n += 1
        frame_ref._obj.value = self.n
        self._sentinel(111)
        return self.n < self.frames

    def _SFX_LateUpdate(self):
        return 0

    def _SFX_BeginRender(self):
        arm_summon(self.mem, active=1 if self.n in (2, 3) else 0)
        if self.n not in (2, 3):
            struct.pack_into("<Q", self.mem.buf, X64["summon_rec"], 0)
        set_camera(self.mem, h=300 if self.n < 3 else 256)
        prims = []
        for i in range(2):
            c, body = _ft3(0x0BB, 0, [uv(i, 0)] * 3, [xy(i, self.n)] * 3)
            prims.append((c, body, 16 * (i + 1)))
        if self.n == 2:
            prims.append((H.DR_MOVE, struct.pack("<5I", 0x01000000 | H.DR_MOVE << 24, 704 << 16 | 256,
                                                 64 << 16 | 128, 704 << 16 | 384, 0), 0))
            # a screen-area source (SFXScreenShot): never a VRAM move
            prims.append((H.DR_MOVE, struct.pack("<5I", 0x01000000 | H.DR_MOVE << 24, 0 << 16 | 0,
                                                 2 << 16 | 1, 640 << 16 | 0, 0), 0))
        if self.n == 3:                                           # read back what frame 2's walk did to VRAM
            for attr, (x, y) in (("stored_after", (704, 384)), ("screen_dst", (640, 0))):
                out, op = buf(4, 0)
                self.cb(code(101), x, y, 2, 1, op)
                setattr(self, attr, bytes(out))
        self._prims = []
        for c, body, otz in prims:
            raw = (C.c_ubyte * (4 + len(body)))()
            raw[3] = len(body) // 4
            C.memmove(C.addressof(raw) + 4, body, len(body))
            raw[7] = c
            self._keep.append(raw)
            self._prims.append((C.addressof(raw), otz))
        self.emitted = [(c, body, otz) for c, body, otz in prims]
        self.all_emitted = getattr(self, "all_emitted", []) + self.emitted
        return True

    def _SFX_GetPrim(self, otz_ref):
        if not self._prims:
            return None
        ptr, otz = self._prims.pop(0)
        otz_ref._obj.value = otz
        return ptr

    def _SFX_UpdateCamera(self, _):
        self._sentinel(999)
        if self.n < 2:
            return None
        f13 = (C.c_float * 13)(*[float(self.n * 100 + i) for i in range(13)])
        self._keep.append(f13)
        return C.addressof(f13)


def test_play_walks_the_frames_in_the_study_hosts_order_and_summarises():
    log = []
    m = fake_image(log=log)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    dll = FakePlugin(m, frames=4, log=log)
    rows_seen = []
    res = S.play(dll, b"container", 227, image=img, pre_update=lambda n: log.append("pre"),
                 on_frame=rows_seen.append)
    calls = [x for x in log if isinstance(x, str)]
    assert calls[:4] == ["SFX_InitSystem", "SFX_InitBattle", "SFX_Play", "SFX_SendIntData"]
    one = calls[4:4 + 8]
    assert one == ["pre", "SFX_Update", "SFX_LateUpdate", "SFX_BeginRender", "SFX_GetPrim", "SFX_GetPrim",
                   "SFX_GetPrim", "SFX_UpdateCamera"]
    assert dll.play_args[0] == 227 and dll.play_args[1] == b"container"
    assert res["frames"] == 4 and res["ended_at"] == 3 and res["native_frame_index"] == 4
    assert res["h_changes"] == [(3, 256)] and res["creature_window"] == (2, 3, 2)
    assert res["camera_frames"] == 3 and res["prims_total"] == 10
    sha = hashlib.sha256()
    for c, body, otz in dll.all_emitted:
        sha.update(body)
        sha.update(struct.pack("<i", otz))
    assert res["stream_sha256"] == sha.hexdigest()
    assert res["dr_move_dst_cells"] == {"x704_y384": {"blits": 1, "from": ["x704_y256"], "frames": [2, 2]}}
    assert res["vram_uploads"] == [[704, 256, 2, 1], [0, 0, 2, 1]] and res["request_flgs"] == 1
    # the pinned columns were read between the walk and the camera update, on every frame
    assert [r["frame"] for r in rows_seen] == [1, 2, 3, 4]
    assert [r["H"] for r in rows_seen] == [300, 300, 256, 256]
    assert [r["bones"] for r in rows_seen] == [False, True, True, False]
    # the 13 floats SFX_UpdateCamera returns ride along (None where it returned nothing)
    assert rows_seen[0]["f13"] is None and rows_seen[1]["f13"] == tuple(float(200 + i) for i in range(13))
    # the DR_MOVE the plugin emitted on frame 2 was EXECUTED on the host's VRAM (Play uploaded 0x11 bytes
    # at (704,256); the move copied them to (704,384)), and a screen-area source is not
    assert dll.stored_after == b"\x11" * 4 and dll.screen_dst == b"\0" * 4
    # bind() declared the exports' C signatures
    assert dll.SFX_GetPrim.restype is C.c_void_p and dll.SFX_Update.restype is C.c_bool
    # SFX_UpdateCamera's pointer is dereferenced (the 13 floats): a c_int restype would truncate it on x64
    assert dll.SFX_UpdateCamera.restype is C.c_void_p and dll.SFX_UpdateCamera.argtypes == [C.c_int32]
    assert res["roll"] == 0 and res["seed_word"] is None
    assert not any(isinstance(e, tuple) and e[0] == "write" for e in log)    # roll 0 writes nothing


class CreaturePlugin(FakePlugin):
    """The fake plugin with a creature: the packet arena alternates halves every tick (its source for the
    NEXT tick is set when a tick ends, as SFX_Update re-bases onto it), and the creature is composed into
    the tick's half on frames 2 and 3 only. Frames 4-5 draw nothing, so the record keeps frame 3's block:
    outside frame 4's half, but INSIDE frame 5's (the halves line up again) -- the stale case the moved
    test exists for."""

    def _SFX_Play(self, *a):
        super()._SFX_Play(*a)
        struct.pack_into("<Q", self.mem.buf, HOST["arena_src"], BASE + HALF[1])        # tick 1's half

    def _SFX_BeginRender(self):
        r = super()._SFX_BeginRender()
        half = self.n % 2
        if self.n in (2, 3):
            self.last = arm_creature(self.mem, half=half, bones_at=0x100 * self.n, counter=self.n) + 0x100 * self.n
        elif self.n >= 4:
            arm_creature(self.mem, half=half, counter=self.n)
            struct.pack_into("<Q", self.mem.buf, SDATA + X64["data_bones"], self.last)   # frame 3's block
        return r

    def _SFX_UpdateCamera(self, _):
        struct.pack_into("<Q", self.mem.buf, HOST["arena_src"], BASE + HALF[(self.n + 1) % 2])
        return super()._SFX_UpdateCamera(_)


def test_the_frame_loop_reads_the_creature_and_catches_a_stale_block():
    m = fake_image(size=BIG)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    dll = CreaturePlugin(m, frames=5)
    res = S.play(dll, b"x", 227, image=img, bone_count=3, keep_prims=True)
    s = [r["summon"] for r in res["rows"]]
    assert [x["in_arena"] for x in s] == [None, True, True, False, True]  # frame 5: frame 3's block, its half
    assert [x["moved"] for x in s] == [False, True, True, False, False]   # ...but NOT composed again
    assert [x["arena_off"] for x in s] == [None, 0x200, 0x300, None, 0x300]
    assert s[1]["bones"] == [((k + 1,) * 9, (k, -k, 100 * k)) for k in range(3)]
    assert all("ptr" not in x for x in s)                                 # an address never leaves the loop
    # the kept primitives are the walk's own records
    first = res["rows"][0]["prim_records"]
    otz, n = struct.unpack_from("<iH", first, 0)
    assert (otz, n) == (16, 28) and len(first) == 2 * (6 + 28)
    assert sum(len(r["prim_records"]) > 0 for r in res["rows"]) == 5
    # a default run (the study's) carries neither
    res = S.play(CreaturePlugin(fake_image(size=BIG), frames=2), b"x", 1, image=img)
    assert all("summon" not in r and "prim_records" not in r for r in res["rows"])


class RedrawPlugin(CreaturePlugin):
    """Draws on frames 2 and 4 at the SAME arena offset of the same half (frame 3 draws nothing): frame 4's
    block sits at frame 2's address, so only the motion counter says it is new (Ark f786)."""

    def _SFX_BeginRender(self):
        r = FakePlugin._SFX_BeginRender(self)
        half = self.n % 2
        if self.n in (2, 4):
            self.count = self.n
            self.last = arm_creature(self.mem, half=half, bones_at=0x100, counter=self.count) + 0x100
        elif self.n >= 3:
            arm_creature(self.mem, half=half, counter=self.count)                 # not redrawn: counter held
            struct.pack_into("<Q", self.mem.buf, SDATA + X64["data_bones"], self.last)
        return r


def test_a_redraw_at_the_same_address_is_told_apart_by_the_motion_counter():
    from ff9mapkit.summons.view import creature as CR
    m = fake_image(size=BIG)
    res = S.play(RedrawPlugin(m, frames=5), b"x", 227, image=M.PinnedImage(m, BASE, X64_SHA, arch="x64"),
                 bone_count=3)
    # as the capture records them: the row's block index stands for "a block was read"
    s = [dict(r["summon"], bones_row=0 if r["summon"]["bones"] else -1) for r in res["rows"]]
    assert [x["moved"] for x in s] == [False, True, False, False, False]      # frame 4: same address
    assert [x["counter"] for x in s][1:] == [2, 2, 4, 4]
    assert [x["in_arena"] for x in s] == [None, True, False, True, False]
    assert [CR.drawn(x, s[i - 1] if i else None) for i, x in enumerate(s)] == [False, True, False, True, False]


# =========================================================== the props (viewing plan R5)
GEO, DATA3, DATA9, STALE = 0x440000, 0x450000, 0x451000, 0x452000     # fake RAM RVAs
SLOT = lambda i: HOST["effarr"] + i * HOST["eff_stride"]               # noqa: E731


def arm_props(m, base=BASE):
    """The decoder, the PSX context (with its view word), one GEOM in KSEG0 RAM (1 bone, 1 mesh, 3 vertices;
    its vertices-per-bone pointer GEOM-relative, its positions pointer a PSX address -- both of the loader's
    forms) and three eff slots: 3 active drawing the GEOM, 9 active with a GEOM address that decodes to
    nothing and a stale last-draw matrix, 5 holding data but inactive."""
    struct.pack_into("<I", m.buf, HOST["kseg0_sub"], 0x80000000)
    struct.pack_into("<Q", m.buf, HOST["kseg0_add"], base + RAM)
    struct.pack_into("<Q", m.buf, HOST["psxctx"], base + CTX)
    struct.pack_into("<I", m.buf, CTX + HOST["psxctx_view"], 0x801C1DC8)
    m.buf[GEO:GEO + 4] = bytes([0, 0, 1, 1])
    struct.pack_into("<II", m.buf, GEO + 0x18 + 0x14, 0x40, _psx(GEO + 0x60))   # vpb (relative), positions (PSX)
    struct.pack_into("<H", m.buf, GEO + 0x40, 3)
    struct.pack_into("<12h", m.buf, GEO + 0x60, 100, 0, 0, 0, 0, 50, 0, 0, 0, 0, 25, 0)
    for slot, data, active in ((3, DATA3, 1), (9, DATA9, 1), (5, DATA9, 0)):
        struct.pack_into("<Q", m.buf, SLOT(slot), base + data)
        m.buf[SLOT(slot) + HOST["eff_active"]] = active
        struct.pack_into("<HHH", m.buf, SLOT(slot) + HOST["eff_shade"], 2, 0, 0)
    m.buf[DATA3 + HOST["data_parent_bone"]] = 4
    struct.pack_into("<I", m.buf, DATA3 + HOST["data_geom"], _psx(GEO))
    struct.pack_into("<9h", m.buf, DATA3 + HOST["data_anchor"], *[4096, 0, 0, 0, 4096, 0, 0, 0, 4096])
    struct.pack_into("<I", m.buf, DATA9 + HOST["data_geom"], 0x1F000010)
    struct.pack_into("<Q", m.buf, DATA9 + X64["data_bones"], base + STALE)
    struct.pack_into("<9h2x3i", m.buf, STALE, *[2048] * 9, 1, 2, 3)


def test_the_prop_reads_follow_the_slots_their_geoms_and_the_view_word(monkeypatch):
    m = fake_image(size=BIG)
    start = arm_creature(m)
    arm_props(m)
    struct.pack_into("<Q", m.buf, DATA3 + X64["data_bones"], start + 0x40)     # slot 3 drew into this arena
    struct.pack_into("<9h2x3i", m.buf, start - BASE + 0x40, *range(1, 10), 11, -12, 13)
    # slot 3's three halfwords differ (a swapped pin reads another's value); the parent bone is ONE byte
    for key, v in (("eff_shade", 2), ("eff_drawoff", 7), ("eff_slice", 9)):
        struct.pack_into("<H", m.buf, SLOT(3) + HOST[key], v)
    m.buf[DATA3 + HOST["data_parent_bone"] + 1] = 0xFF
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    assert img.prop_pins and img.view_word() == 0x801C1DC8
    g = img.geom_record(_psx(GEO))
    assert g["nv"] == [3] and len(g["head"]) == 0x18 + 0x28 and g["head"][2:4] == b"\x01\x01"
    assert g["pool"] == struct.pack("<12h", 100, 0, 0, 0, 0, 50, 0, 0, 0, 0, 25, 0)
    assert img.geom_record(0x1F000010) is None                     # decodes to nothing
    m.buf[GEO + 2] = 0
    assert img.geom_record(_psx(GEO)) is None                      # an implausible header is not followed
    m.buf[GEO + 2] = 1
    slots = img.sample_effslots(start, start + 0x800)
    assert [s["slot"] for s in slots] == [3, 9], "only the ACTIVE slots, in slot order"
    s3, s9 = slots
    assert (s3["parent_bone"], s3["enc"], s3["m_off"], s3["shade"], s3["drawoff"], s3["slice"]) == \
        (4, _psx(GEO), 0x40, 2, 7, 9)
    # the matrix is read where it points even inside the arena: the export decides whether it is this tick's
    assert s3["m"] == (tuple(range(1, 10)), (11, -12, 13))
    assert s3["anchor"] == ((4096, 0, 0, 0, 4096, 0, 0, 0, 4096), (0, 0, 0)) and s3["geom"]["nv"] == [3]
    assert s9["m_off"] is None and s9["m"] == ((2048,) * 9, (1, 2, 3)) and s9["geom"] is None
    # no arena bounds: the last-draw matrix is read where it points, never placed in an arena
    assert img.sample_effslots(None, None)[0]["m_off"] is None
    # the arena's bytes: only within plausible bounds
    assert len(img.arena_bytes(start, start + 0x800)) == 0x800
    assert img.arena_bytes(start, None) is None and img.arena_bytes(start, start - 4) is None
    assert img.arena_bytes(start, start) == b"", "a tick that wrote nothing has an empty arena, not an unread one"
    assert img.arena_bytes(start, start + M.ARENA_MAX + 4) is None
    monkeypatch.setattr(M, "ARENA_MAX", 0x800)                     # the bound itself is read, one past it not
    assert len(img.arena_bytes(start, start + 0x800)) == 0x800 and img.arena_bytes(start, start + 0x801) is None


POOL = 0x500000                                                       # a big readable vertex pool (RVA)


def arm_geom(m, bc, vpbs, pos=None, vpb_ptr=None):
    """A GEOM at ``GEO`` with ``bc`` bones and one mesh per ``vpbs`` entry (its vertices-per-bone list):
    mesh i's vertices-per-bone sit at GEO+0x2000+0x100*i (a GEOM-relative pointer, past any header), its
    positions at POOL+0x1000*i (a PSX pointer). ``pos`` / ``vpb_ptr`` override the pointers (every mesh)."""
    m.buf[GEO:GEO + 4] = bytes([0, 0, bc, len(vpbs)])
    desc0 = 0x18 + 4 * (bc - 1)
    for i, vpb in enumerate(vpbs):
        struct.pack_into("<%dH" % bc, m.buf, GEO + 0x2000 + 0x100 * i, *vpb)
        struct.pack_into("<II", m.buf, GEO + desc0 + 0x28 * i + 0x14,
                         0x2000 + 0x100 * i if vpb_ptr is None else vpb_ptr,
                         _psx(POOL + 0x1000 * i) if pos is None else pos)


def test_a_geom_record_holds_every_mesh_and_refuses_what_no_geom_is():
    m = fake_image(size=BIG)
    arm_creature(m)
    arm_props(m)
    m.buf[POOL:POOL + 0x10000] = bytes(range(256)) * 256
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    arm_geom(m, 3, [(1, 0, 2), (0, 2, 0)])
    g = img.geom_record(_psx(GEO))
    assert g["nv"] == [3, 2] and len(g["head"]) == 0x18 + 4 * 2 + 0x28 * 2
    assert g["pool"] == m.buf[POOL:POOL + 24] + m.buf[POOL + 0x1000:POOL + 0x1000 + 16], \
        "each mesh's own count from its own pointer, in mesh order"
    # a mesh with no vertices needs no pool: its positions pointer is never followed
    arm_geom(m, 3, [(0, 0, 0)], pos=0x1F000010)
    assert img.geom_record(_psx(GEO)) == {"enc": _psx(GEO), "head": bytes(m.buf[GEO:GEO + 0x18 + 8 + 0x28]),
                                          "pool": b"", "nv": [0]}
    # ...but one with vertices and an undecodable pool, or an undecodable vertices-per-bone, is no record
    arm_geom(m, 3, [(1, 0, 0)], pos=0x1F000010)
    assert img.geom_record(_psx(GEO)) is None
    arm_geom(m, 3, [(1, 0, 0)], vpb_ptr=0x1F000010)
    assert img.geom_record(_psx(GEO)) is None
    # the bounds, each against the value just inside it (no meshes / no bones: no GEOM either)
    for bc, vpbs, ok in ((1, [], False), (0, [()], False),
                         (1, [(1,)] * M.GEOM_MAX_MESHES, True), (1, [(1,)] * (M.GEOM_MAX_MESHES + 1), False),
                         (M.GEOM_MAX_BONES, [(1,) + (0,) * (M.GEOM_MAX_BONES - 1)], True),
                         (M.GEOM_MAX_BONES + 1, [(1,) + (0,) * M.GEOM_MAX_BONES], False),
                         (3, [(M.GEOM_MAX_VERTS, 0, 0)], True), (3, [(M.GEOM_MAX_VERTS, 1, 0)], False),
                         (1, [(50000,)] * 2, True), (1, [(50000,)] * 3, False)):     # the pool cap: 1 MiB
        arm_geom(m, bc, vpbs)
        assert (img.geom_record(_psx(GEO)) is not None) is ok, (bc, len(vpbs), vpbs[:1])


def test_arena_gaps_are_every_byte_no_returned_packet_covers():
    raw = bytes(range(64))
    got = S.arena_gaps(raw, [(8, 8), (16, 16), (40, 4), (100, 8), (-4, 8)])   # the last two lie outside
    recs, k = [], 0
    while k < len(got):
        off, n = struct.unpack_from("<iI", got, k)
        recs.append((off, got[k + 8:k + 8 + n]))
        k += 8 + n
    assert recs == [(0, raw[0:8]), (32, raw[32:40]), (44, raw[44:64])]
    assert S.arena_gaps(raw, []) == struct.pack("<iI", 0, 64) + raw         # nothing returned: one gap
    assert S.arena_gaps(raw, [(0, 64)]) == b"" and S.arena_gaps(None, [(0, 8)]) == b""
    # a packet crossing the arena's end covers to the end: its bytes are never a gap's
    assert S.arena_gaps(raw, [(60, 8)]) == struct.pack("<iI", 0, 60) + raw[:60]
    # a packet inside another (or overlapping it) never re-opens a gap the outer one covers
    assert S.arena_gaps(raw, [(8, 32), (12, 4)]) == struct.pack("<iI", 0, 8) + raw[:8] + \
        struct.pack("<iI", 40, 24) + raw[40:]
    assert S.arena_gaps(raw, [(8, 16), (20, 8)]) == struct.pack("<iI", 0, 8) + raw[:8] + \
        struct.pack("<iI", 28, 36) + raw[28:]


class RealMem(M.BufferMemory):
    """A buffer whose fake addresses ARE its real ones: the frame loop reads the packets the fake plugin
    returns through ``ctypes`` (real memory), the pinned image through this seam -- so a packet written into
    the arena half here is the same bytes for both."""

    def __init__(self, size):
        self.buf = bytearray(size)
        self._arr = (C.c_ubyte * size).from_buffer(self.buf)
        self.base = C.addressof(self._arr)


def real_image(size=BIG):
    m = RealMem(size)
    m.buf[0:2] = b"MZ"
    struct.pack_into("<I", m.buf, 0x3C, E_LFANEW)
    m.buf[E_LFANEW:E_LFANEW + 4] = b"PE\0\0"
    struct.pack_into("<H", m.buf, E_LFANEW + 4, X64["machine"])
    struct.pack_into("<I", m.buf, E_LFANEW + 8, X64["stamp"])
    struct.pack_into("<H", m.buf, E_LFANEW + 24, 0x20B)
    struct.pack_into("<I", m.buf, E_LFANEW + 24 + 56, X64["size_of_image"])
    return m


class PropPlugin(FakePlugin):
    """The fake plugin, its packets written INTO this tick's arena half the way the plugin's bump allocator
    lays them out: an 8-byte head, a draw's 32-byte matrix block, the packets, a 16-byte tail. Slot 3's
    last-draw matrix is this tick's block. The halves alternate (``SFX_Update`` re-bases onto
    ``[arena_src]``)."""

    def __init__(self, mem, frames=4, log=None):
        super().__init__(mem, frames, log)
        arm_props(mem, base=mem.base)
        self.ticks = []                                  # (start, end) of each tick's arena, buffer offsets

    def _src(self, half):
        """``[arena_src]`` for the tick that will use ``half``."""
        return self.mem.base + HALF[half]

    def _SFX_Play(self, *a):
        super()._SFX_Play(*a)
        struct.pack_into("<Q", self.mem.buf, HOST["arena_src"], self._src(1))

    def _SFX_BeginRender(self):
        r = super()._SFX_BeginRender()
        start = HALF[self.n % 2] + HOST["arena_rebase"]
        b = self.mem.buf
        b[start:start + 8] = b"\xaa" * 8
        struct.pack_into("<9h2x3i", b, start + 8, 4096, 0, 0, 0, 4096, 0, 0, 0, 4096, self.n, -self.n, 7)
        at, self._prims = start + 40, []
        for c, body, otz in self.emitted:
            b[at:at + 4] = bytes([0, 0, 0, len(body) // 4])
            b[at + 4:at + 4 + len(body)] = body
            b[at + 7] = c
            self._prims.append((self.mem.base + at, otz))
            at += 4 + len(body)
        b[at:at + 16] = b"\xee" * 16
        struct.pack_into("<I", b, CTX + HOST["psxctx_cursor"], _psx(at + 16))
        struct.pack_into("<Q", b, DATA3 + X64["data_bones"], self.mem.base + start + 8)
        self.ticks.append((start, at + 16))
        return r

    def _SFX_UpdateCamera(self, _):
        struct.pack_into("<Q", self.mem.buf, HOST["arena_src"], self._src((self.n + 1) % 2))
        return super()._SFX_UpdateCamera(_)


def _gap_recs(got):
    recs, k = [], 0
    while k < len(got):
        off, n = struct.unpack_from("<iI", got, k)
        recs.append((off, got[k + 8:k + 8 + n]))
        k += 8 + n
    return recs


def _tick_matrix(n):
    return struct.pack("<9h2x3i", 4096, 0, 0, 0, 4096, 0, 0, 0, 4096, n, -n, 7)


class OpsPlugin(PropPlugin):
    """PropPlugin with a VRAM write in each phase the walk does not cover -- InitBattle, SFX_Update (a
    MOVE_IMAGE, and a load with no height), SFX_LateUpdate, SFX_UpdateCamera -- and a view word the walk
    changes every tick."""

    def _load(self, x, y, w, h, fill):
        src, sp = buf(max(1, 2 * w * h), fill)
        self._keep.append(src)
        self.cb(code(100), x, y, w, h, sp)

    def _SFX_InitBattle(self, p):
        self._load(900, 300, 2, 1, 0x33)
        return 0

    def _SFX_Update(self, frame_ref):
        r = super()._SFX_Update(frame_ref)
        if self.n == 1:                                   # Play's 0x11 bytes at (704,256) -> (960,0)
            rect = (C.c_int16 * 4)(704, 256, 2, 1)
            self._keep.append(rect)
            self.cb(code(102), 960, 0, 0, 0, C.addressof(rect))
        if self.n == 2:
            self._load(0, 0, 2, 0, 0x99)                  # no height: logged, writes nothing
        return r

    def _SFX_LateUpdate(self):
        if self.n == 2:
            self._load(100, 400, 2, 1, 0x44)
        return 0

    def _SFX_BeginRender(self):
        r = super()._SFX_BeginRender()
        struct.pack_into("<I", self.mem.buf, CTX + HOST["psxctx_view"], 0x80100000 + self.n)
        return r

    def _SFX_UpdateCamera(self, _):
        if self.n == 3:
            self._load(200, 400, 2, 1, 0x55)
        return super()._SFX_UpdateCamera(_)


def _cap_of(res):
    from ff9mapkit.sfxhost import capture as CAP
    res.update(outcome="ok", plugin_sha256=X64_SHA)
    return CAP.build(res, container_sha256=hashlib.sha256(b"x").hexdigest(), container_source="t",
                     kit_version="t", container=b"x")


def test_every_phase_s_vram_write_is_logged_where_it_happened_and_replays():
    from ff9mapkit.summons.view import vram as V
    m = real_image()
    dll = OpsPlugin(m, frames=4)
    res = S.play(dll, b"x", 227, image=M.PinnedImage(m, m.base, X64_SHA, arch="x64"), props=True)
    rows = res["rows"]
    assert [(row, ph, kind) for _s, row, ph, kind, _a, _d in res["vram_log"]] == [
        (-1, "init", "load"), (-1, "play", "load"), (-1, "play", "load"),
        (0, "update", "move"),
        (1, "update", "load"), (1, "late", "load"), (1, "walk", "dr_move"), (1, "walk", "screenshot"),
        (2, "walk", "store"), (2, "walk", "store"), (2, "camera", "load")]
    log = res["vram_log"]
    assert log[3][4] == (704, 256, 2, 1, 960, 0) and log[3][5] is None
    assert log[4][4] == (0, 0, 2, 0, 0, 0) and log[4][5] is None, "a load with no height carries no bytes"
    assert log[10][5] == b"\x55" * 4 and [e[0] for e in log] == list(range(len(log)))
    # the view word before the update is the one the last walk left; after this walk, this tick's
    assert [(r["arena"]["view_pre"], r["arena"]["view"]) for r in rows] == \
        [(0x801C1DC8, 0x80100001)] + [(0x80100000 + k, 0x80100001 + k) for k in range(1, 4)]
    # the cursor is exactly where the tick's arena ends, and the gaps are exactly the head + the draw's
    # matrix block and the tail -- on every row
    for k, (r, (s, e)) in enumerate(zip(rows, dll.ticks)):
        assert r["arena"]["cursor"] == e - s
        assert _gap_recs(r["gaps"]) == [(0, b"\xaa" * 8 + _tick_matrix(k + 1)), (e - s - 16, b"\xee" * 16)]
    cap = _cap_of(res)
    assert V.replay(cap) == [bytes.fromhex(r["vram_sha"]) for r in rows]
    assert V.replay(cap, drop=("move",))[0] != cap.vram_sha[0], "the update's MOVE_IMAGE is in the log"


class NoArenaPlugin(PropPlugin):
    """PropPlugin whose ``[arena_src]`` is ``src``: 0 (unread) or an address outside the plugin image."""
    src = 0

    def _src(self, half):
        return self.src


@pytest.mark.parametrize("src", [0, "past the image", 0x10])
def test_an_arena_start_outside_the_plugin_image_is_an_unread_one(src):
    m = real_image()
    dll = NoArenaPlugin(m, frames=3)
    dll.src = m.base + X64["size_of_image"] if src == "past the image" else src
    res = S.play(dll, b"x", 227, image=M.PinnedImage(m, m.base, X64_SHA, arch="x64"), props=True)
    for k, r in enumerate(res["rows"]):
        assert r["arena"] == {"start": None, "cursor": None, "view_pre": 0x801C1DC8, "view": 0x801C1DC8}
        assert set(struct.unpack("<%di" % (len(r["prim_offs"]) // 4), r["prim_offs"])) == {-1}
        assert r["gaps"] == b""
        s3 = r["effslots"][0]
        assert s3["slot"] == 3 and s3["m_off"] is None and s3["m"] == ((4096, 0, 0, 0, 4096, 0, 0, 0, 4096),
                                                                         (k + 1, -k - 1, 7))
    back = _cap_of(res)                                    # and it is still a capture
    assert all(a["start"] is None for a in back.arena) and set(back.prim_off) == {-1}


class EmptyTickPlugin(PropPlugin):
    """PropPlugin whose tick 2 writes NOTHING to its arena: no packet, no block, the cursor left at the start
    (measured: the first ten ticks of Bahamut and the last fifty, 74 of Carbuncle's 144)."""

    def _SFX_BeginRender(self):
        r = super()._SFX_BeginRender()
        if self.n == 2:
            start = self.ticks[-1][0]
            self._prims = []
            struct.pack_into("<I", self.mem.buf, CTX + HOST["psxctx_cursor"], _psx(start))
            self.ticks[-1] = (start, start)
        return r


def test_a_tick_that_wrote_nothing_has_an_empty_arena_not_an_unread_one(tmp_path):
    from ff9mapkit.sfxhost import capture as CAP
    m = real_image()
    dll = EmptyTickPlugin(m, frames=3)
    res = S.play(dll, b"x", 227, image=M.PinnedImage(m, m.base, X64_SHA, arch="x64"), props=True)
    empty = res["rows"][1]
    assert empty["arena"]["start"] == dll.ticks[1][0] and empty["arena"]["cursor"] == 0
    assert (empty["prims"], empty["prim_offs"], empty["gaps"]) == (0, b"", b"")
    assert empty["effslots"][0]["m_off"] is None, "a block past an empty arena's cursor is not this tick's"
    assert res["rows"][2]["arena"]["cursor"] == dll.ticks[2][1] - dll.ticks[2][0] > 0
    back = CAP.read(CAP.write(_cap_of(res), tmp_path / "x.ff9cast"))
    assert back.arena[1]["cursor"] == 0 and back.arena[1]["start"] is not None


class RewritePlugin(PropPlugin):
    """PropPlugin whose GEOM's first vertex moves on tick 3 only (a prop that animates its pool)."""

    def _SFX_BeginRender(self):
        r = super()._SFX_BeginRender()
        struct.pack_into("<h", self.mem.buf, GEO + 0x60, 101 if self.n == 3 else 100)
        return r


def test_a_geom_whose_pool_changes_is_a_second_geom_and_its_return_the_first():
    m = real_image()
    res = S.play(RewritePlugin(m, frames=4), b"x", 227, image=M.PinnedImage(m, m.base, X64_SHA, arch="x64"),
                 props=True)
    assert [r["effslots"][0]["geom"] for r in res["rows"]] == [0, 0, 1, 0]
    a, b = res["geoms"]
    assert a["head"] == b["head"] and a["enc"] == b["enc"] and a["nv"] == b["nv"] == [3]
    assert (a["pool"][:2], b["pool"][:2]) == (struct.pack("<h", 100), struct.pack("<h", 101))
    assert a["pool"][2:] == b["pool"][2:]


def test_a_props_run_records_the_arena_the_slots_and_every_vram_write():
    from ff9mapkit.sfxhost import capture as CAP
    from ff9mapkit.summons.view import vram as V
    m = real_image()
    img = M.PinnedImage(m, m.base, X64_SHA, arch="x64")
    dll = PropPlugin(m, frames=4)
    res = S.play(dll, b"x", 227, image=img, props=True)
    rows = res["rows"]
    # the arena: the tick's half (as an RVA), the cursor, the view word before the update and after the walk
    assert [r["arena"]["start"] for r in rows] == [HALF[1 - k % 2] + HOST["arena_rebase"] for k in range(4)]
    assert all(r["arena"]["view_pre"] == r["arena"]["view"] == 0x801C1DC8 for r in rows)
    # every packet's offset in its arena, in walk order: right after the head and the matrix block
    offs = [struct.unpack("<%di" % (len(r["prim_offs"]) // 4), r["prim_offs"]) for r in rows]
    assert offs[0] == (40, 40 + 32) and len(offs[1]) == 4                  # frame 2 also emits two DR_MOVEs
    assert all(o < r["arena"]["cursor"] for r, os_ in zip(rows, offs) for o in os_)
    # the gaps: the head, the matrix block (the draw's own transform), the tail -- and nothing a packet holds
    first = rows[0]["gaps"]
    assert struct.unpack_from("<iI", first, 0) == (0, 40) and first[8:16] == b"\xaa" * 8
    assert struct.unpack_from("<9h2x3i", first, 16) == (4096, 0, 0, 0, 4096, 0, 0, 0, 4096, 1, -1, 7)
    assert first.endswith(b"\xee" * 16)
    # the slots: 3 drew into this tick's arena, 9 points at a stale block; the GEOM is returned once
    s3 = rows[1]["effslots"][0]
    assert (s3["slot"], s3["m_off"], s3["geom"]) == (3, 8, 0) and len(res["geoms"]) == 1
    assert all("geom" in s and not isinstance(s["geom"], dict) for r in rows for s in r["effslots"])
    # the VRAM log: Play's two loads, frame 2's executed DR_MOVE and skipped screenshot (the walk), frame 3's
    # two stores (issued in BeginRender: the walk), each with its frame ROW and phase
    log = [(row, ph, kind) for _s, row, ph, kind, _a, _d in res["vram_log"]]
    assert log == [(-1, "play", "load"), (-1, "play", "load"), (1, "walk", "dr_move"), (1, "walk", "screenshot"),
                   (2, "walk", "store"), (2, "walk", "store")]
    assert res["vram_log"][0][5] == b"\x11" * 4 and [e[0] for e in res["vram_log"]] == list(range(6))
    # THE END-TO-END CHECK: a capture of this run replays to the host's own VRAM on every frame
    res.update(outcome="ok", plugin_sha256=X64_SHA)
    cap = CAP.build(res, container_sha256=hashlib.sha256(b"x").hexdigest(), container_source="t",
                    kit_version="t", container=b"x")
    assert V.replay(cap) == [bytes.fromhex(r["vram_sha"]) for r in rows]
    assert V.replay(cap, drop=("dr_move",))[1:] != cap.vram_sha[1:], "the walk's DR_MOVE is in the log"
    # a default run is the study's: none of it
    m2 = real_image()
    plain = S.play(PropPlugin(m2, frames=2), b"x", 1, image=M.PinnedImage(m2, m2.base, X64_SHA, arch="x64"))
    assert "geoms" not in plain and "vram_log" not in plain
    assert all(k not in r for r in plain["rows"] for k in ("arena", "prim_offs", "gaps", "effslots", "vram_sha"))


def test_a_build_without_the_prop_pins_cannot_read_the_props(monkeypatch):
    sha = "e" * 64
    host = {k: v for k, v in HOST.items() if k != "effarr"}
    monkeypatch.setitem(sfxplugin.PINNED_BUILDS, sha, dict(X64, host=host))
    img = M.PinnedImage(fake_image(), BASE, sha, arch="x64")
    assert img.creature_pins and not img.prop_pins
    with pytest.raises(ValueError, match="prop pins"):
        S.play(FakePlugin(fake_image(), frames=1), b"x", 1, image=img, props=True)


def test_the_child_ships_every_byte_field_as_base64_and_back():
    from ff9mapkit.sfxhost import child
    import copy
    res = {"rows": [{"prim_records": b"\x01", "prim_offs": b"\x02\x00\x00\x00\xff\xff\xff\xff",
                     "gaps": b"\x00" * 9, "n": 0}, {"prim_records": b"", "prim_offs": b"", "gaps": b"", "n": 1}],
           "geoms": [{"enc": 5, "head": b"\x00\x00\x01\x01", "pool": b"\xff" * 8, "nv": [1]}],
           "vram_log": [(0, -1, "play", "load", (1, 2, 3, 4, 0, 0), b"\x07\x08"),
                        (1, 0, "walk", "dr_move", (1, 2, 3, 4, 5, 6), None)]}
    want = copy.deepcopy(res)
    child._encode_bytes(res)
    wire = json.loads(json.dumps(res))                                    # it survives the JSON line
    child._decode_bytes(wire)
    assert wire == want, "every field comes back as it was sent, bytes as bytes and the log as tuples"
    with pytest.raises(ValueError):
        child._decode_bytes({"geoms": [{"head": "not base64!"}]})
    with pytest.raises(ValueError):
        child._decode_bytes({"rows": [{"prim_offs": "####"}]})


def test_no_address_leaves_the_child_in_a_host_error():
    from ff9mapkit.sfxhost import child
    res = {"host_errors": ["OSError('exception: access violation reading 0x00007FF6DEADBEEF')",
                           "code 0x1234 at 0xDEADBEEF", ValueError("bad 0x7ff6aaaabbbb")]}
    child._scrub(res)
    assert res["host_errors"] == ["OSError('exception: access violation reading 0x?')", "code 0x1234 at 0x?",
                                  "bad 0x?"], "an address (8+ hex digits) is blanked; a small code is kept"


def test_the_child_ships_kept_primitives_as_base64_and_back():
    from ff9mapkit.sfxhost import child
    res = {"rows": [{"prim_records": b"\x01\x02\xff"}, {"prim_records": b""}, {"n": 1}]}
    child._encode_prims(res)
    assert res["rows"][0]["prim_records"] == "AQL/" and json.dumps(res)
    child._decode_prims(res)
    assert res["rows"][0]["prim_records"] == b"\x01\x02\xff" and res["rows"][1]["prim_records"] == b""
    with pytest.raises(ValueError):
        child._decode_prims({"rows": [{"prim_records": "not base64!"}]})


def test_a_roll_writes_the_seed_between_init_battle_and_play():
    log = []
    m = fake_image(log=log)
    img = M.PinnedImage(m, BASE, X64_SHA, arch="x64")
    res = S.play(FakePlugin(m, frames=1, log=log), b"x", 1, image=img, roll=2)
    order = [x if isinstance(x, str) else x[0] for x in log]
    assert order.index("SFX_InitBattle") < order.index("write") < order.index("SFX_Play")
    assert res["roll"] == 2 and res["seed_word"] == H.roll_seed(2, 0)
    with pytest.raises(ValueError):
        S.play(FakePlugin(fake_image(), frames=1), b"x", 1, image=None, roll=1)


def test_vram_fill_is_what_a_store_reads_back():
    m = fake_image()
    dll = FakePlugin(m, frames=1)
    got = {}
    orig = dll._SFX_Play

    def play_then_store(*a):
        orig(*a)
        out, op = buf(4, 0)
        dll.cb(code(101), 900, 500, 2, 1, op)                      # STORE_IMAGE from an untouched corner
        got["bytes"] = bytes(out)
    dll._SFX_Play = play_then_store
    dll.SFX_Play = dll._export("SFX_Play")
    S.play(dll, b"x", 1, image=M.PinnedImage(m, BASE, X64_SHA, arch="x64"), vram_fill=0x00FF)
    assert got["bytes"] == b"\xff\x00\xff\x00"


# =========================================================== the child launcher, with stub children
def _stub(body: str) -> str:
    return "import sys, json, hashlib, time\na = json.loads(sys.argv[1])\n" + body


def _launch(script, blob=b"", timeout=30.0, progress=None):
    return K._launch({"x": 1}, blob, timeout=timeout, progress=progress, script=_stub(script))


def test_the_launcher_feeds_stdin_relays_progress_and_collects_the_result():
    seen = []
    rc, out, err, timed_out, _ = _launch(
        "d = sys.stdin.buffer.read()\n"
        "print('%s100', flush=True)\nprint('%s200', flush=True)\n"
        "print('%s' + json.dumps({'sha': hashlib.sha256(d).hexdigest()}))\n"
        % (K.PROGRESS_TAG, K.PROGRESS_TAG, K.RESULT_TAG), blob=b"container bytes", progress=seen.append)
    assert rc == 0 and not timed_out and seen == [100, 200]
    res = json.loads(out[-1][len(K.RESULT_TAG):])
    assert res["sha"] == hashlib.sha256(b"container bytes").hexdigest()


@pytest.mark.parametrize("script, want", [
    ("sys.stderr.write('Assertion failed: 0, file sfx.cpp, line 786\\n'); sys.exit(3)", "assert"),
    ("import os; os._exit(5)", "crash"),
    ("raise SystemExit(1)", "error"),
    ("time.sleep(60)", "timeout"),
])
def test_every_way_a_child_can_end_becomes_a_verdict(script, want):
    rc, out, err, timed_out, secs = _launch(script, timeout=2.0)
    assert H.classify(rc, err, timed_out, False) == want
    if want == "timeout":
        assert secs < 30


def _kit_args(**kw):
    import ff9mapkit
    pkg = Path(ff9mapkit.__file__).resolve().parent
    a = {"root": str(pkg.parent), "pkg": str(pkg)}
    a.update(kw)
    return a


def test_the_child_refuses_a_kit_other_than_the_parents(tmp_path):
    rc, out, err, timed_out, _ = K._launch(_kit_args(pkg=str(tmp_path)), b"", timeout=60)
    assert rc == K.REFUSED_RC and K.REFUSED_TAG + "imported ff9mapkit from" in err and "not the parent kit" in err


def _dummy_bin(tmp_path, data=b"not a DLL -- a stand-in for the staged plugin"):
    d = tmp_path / "bin"
    d.mkdir()
    (d / K.PLUGIN).write_bytes(data)
    return d, hashlib.sha256(data).hexdigest()


def test_the_bootstrap_accepts_the_parents_kit_and_the_child_refuses_a_changed_copy(tmp_path):
    """Positive control for the import pin (the child gets past it into child_main) and the stale-copy
    refusal, which fires on the file the child hashes itself -- before anything is loaded."""
    d, sha = _dummy_bin(tmp_path)
    rc, out, err, timed_out, _ = K._launch(_kit_args(bin=str(d), sha="0" * 64), b"blob", timeout=60)
    assert "not the parent kit" not in err
    assert rc == K.REFUSED_RC and "changed since it was staged" in err


def test_the_child_refuses_an_unpinned_build_before_loading_it(tmp_path):
    d, sha = _dummy_bin(tmp_path)                                  # hashes to itself, but is no pinned build
    rc, out, err, timed_out, _ = K._launch(_kit_args(bin=str(d), sha=sha), b"blob", timeout=60)
    assert rc == K.REFUSED_RC and "not a pinned x64 build" in err  # a LoadLibrary attempt would have failed


@pytest.fixture
def stub_run(monkeypatch):
    """``K.run`` end to end, with the child replaced by a stub script."""
    real = K._launch

    def make(script):
        monkeypatch.setattr(K, "_launch", lambda args, blob, **kw: real(args, blob, script=_stub(script), **kw))
        return K.run(b"container", 42, K.Staged(Path("bin"), X64_SHA, X64), timeout=10)
    return make


def test_run_merges_the_childs_result(stub_run):
    res = stub_run("print('%s' + json.dumps({'effect': 42, 'frames': 7}))" % K.RESULT_TAG)
    assert res["outcome"] == "ok" and res["frames"] == 7 and res["returncode"] == 0
    assert res["plugin_sha256"] == X64_SHA and "seconds" in res


def test_run_without_a_result_is_an_error_with_the_fallback_summary(stub_run):
    res = stub_run("sys.stderr.write('\\n'.join('line %d' % i for i in range(5)) + '\\n')")
    assert res["outcome"] == "error" and res["effect"] == 42
    assert res["container_sha256"] == hashlib.sha256(b"container").hexdigest()
    assert res["stderr_tail"] == ["line 2", "line 3", "line 4"]


def test_a_refusal_is_its_own_verdict_not_a_crash(stub_run):
    res = stub_run("sys.stderr.write('%sthe staged plugin changed\\n'); sys.exit(%d)" % (K.REFUSED_TAG, K.REFUSED_RC))
    assert res["outcome"] == "refused" and res["refused"] == "the staged plugin changed"
    # control: the same exit code WITHOUT the tag is still a crash (the tag is the claim, not the code)
    assert stub_run("sys.exit(%d)" % K.REFUSED_RC)["outcome"] == "crash"


def test_a_result_line_cut_off_mid_write_is_not_a_crash_of_the_caller(stub_run):
    res = stub_run("sys.stdout.write('%s{\"effect\": 42, \"fra'); sys.stdout.flush(); sys.exit(1)" % K.RESULT_TAG)
    assert res["outcome"] == "error"


def test_the_timeout_covers_a_child_that_never_reads_its_container():
    t = time.time()
    rc, out, err, timed_out, _ = _launch("time.sleep(60)", blob=b"x" * (8 << 20), timeout=2.0)
    assert timed_out and time.time() - t < 30


def test_run_validates_before_launching():
    st = K.Staged(Path("nowhere"), X64_SHA, X64)
    with pytest.raises(ValueError):
        K.run(b"", 1, st, caster="nobody")
    with pytest.raises(ValueError):
        K.run(b"", 1, st, mode="other")


def _alive(pid: int) -> bool:
    k32 = C.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)                     # SYNCHRONIZE
    if not h:
        return False
    try:
        return k32.WaitForSingleObject(h, 0) != 0                   # 0 = signalled = exited
    finally:
        k32.CloseHandle(h)


def _kill(pid: int) -> None:
    k32 = C.windll.kernel32
    h = k32.OpenProcess(0x0001, False, pid)                         # PROCESS_TERMINATE
    if h:
        k32.TerminateProcess(h, 1)
        k32.CloseHandle(h)


_GRANDCHILD = (
    "import subprocess\n"
    "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], stdin=subprocess.DEVNULL, "
    "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
    "print('PID', p.pid, flush=True)\n"
    "time.sleep(60)\n")


@pytest.mark.skipif(sys.platform != "win32", reason="the kill-on-close job is a Windows mechanism")
def test_the_job_kills_a_grandchild_when_the_parent_gives_up(monkeypatch):
    rc, out, err, timed_out, _ = _launch(_GRANDCHILD, timeout=3.0)
    pid = int(next(ln for ln in out if ln.startswith("PID")).split()[1])
    assert timed_out
    deadline = time.time() + 10
    while _alive(pid) and time.time() < deadline:
        time.sleep(0.1)
    assert not _alive(pid), "the grandchild outlived the job"
    # control: without the job the same grandchild survives the timeout -- the job is what killed it
    monkeypatch.setattr(K, "_job_for", lambda proc: None)
    rc, out, err, timed_out, _ = _launch(_GRANDCHILD, timeout=3.0)
    pid2 = int(next(ln for ln in out if ln.startswith("PID")).split()[1])
    try:
        assert _alive(pid2)
    finally:
        _kill(pid2)


#: a stand-in for the CLI: it launches a stub effect host through the real launcher (in its job, or --
#: the control -- with no job) and blocks in it; the host writes its pid to a file and sleeps
_STANDIN_CLI = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "from ff9mapkit.sfxhost import child as K\n"
    "if sys.argv[3] == 'nojob':\n"
    "    K._job_for = lambda proc: None\n"
    "host = 'import os, time\\nopen(%r, \"w\").write(str(os.getpid()))\\ntime.sleep(60)\\n' % sys.argv[2]\n"
    "K._launch({}, b'', timeout=60.0, script=host)\n")


@pytest.mark.skipif(sys.platform != "win32", reason="the kill-on-close job is a Windows mechanism")
def test_the_job_kills_the_host_when_the_workspace_stops_the_cli(tmp_path):
    """THE STOP PATH (the Workspace's Summons tab, View in Blender). Stop kills only the shell's direct
    child, the CLI (QProcess.kill = TerminateProcess); the effect host the CLI started must die with it.
    It does because the OS closes the dead CLI's job handle and the job is KILL_ON_JOB_CLOSE -- the
    control, the same run with no job, shows the host surviving the kill."""
    import subprocess
    kit = str(Path(K.__file__).resolve().parents[2])
    standin = tmp_path / "standin_cli.py"
    standin.write_text(_STANDIN_CLI, encoding="utf-8")

    def stop_mid_run(mode):
        pidfile = tmp_path / ("%s.pid" % mode)
        cli = subprocess.Popen([sys.executable, str(standin), kit, str(pidfile), mode])
        try:
            deadline = time.time() + 30
            while time.time() < deadline:
                text = pidfile.read_text().strip() if pidfile.is_file() else ""
                if text.isdigit():
                    break
                time.sleep(0.05)
            assert text.isdigit(), "the stub host never started"
        finally:
            cli.kill()                                # TerminateProcess: what the Workspace's Stop does
            cli.wait(timeout=10)
        return int(text)

    pid = stop_mid_run("job")
    deadline = time.time() + 10
    while _alive(pid) and time.time() < deadline:
        time.sleep(0.1)
    assert not _alive(pid), "the effect host outlived a Stopped CLI"
    pid2 = stop_mid_run("nojob")
    try:
        time.sleep(1.0)
        assert _alive(pid2), "control: with no job the host survives the CLI's kill -- the job is what ends it"
    finally:
        _kill(pid2)
