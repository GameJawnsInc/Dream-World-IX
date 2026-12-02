"""The summon viewing export's LOOK (R5c): textured props. Synthetic only -- every VRAM, CLUT and packet here
is built by the test; no DLL, no game byte, no install, no SCRATCH.

CI item 1 (S2), THE MEMORIA CODEC and THE PAGE IMAGE: ``texture.vram_page_rgba`` decodes a whole 256x256 page
from a whole VRAM the way Memoria's texture cache does (flat ``(TY + y) * 1024 + TX + x`` halfword addressing
at 4/8bpp, a 16/256-entry CLUT at ``x = (clut & 0x3F) * 16``, ``y = clut >> 6``, each 5-bit channel ``<< 3``,
alpha 0 only for ``0x0000``), checked against a slow per-texel reference written from that statement alone.
The control: the creature's ``bgr555_rgba`` display codec must differ.
"""
from __future__ import annotations

import random
import struct

import pytest

from ff9mapkit.sfxhost import core
from ff9mapkit.summons import texture as T

W, H = 1024, 512


def _vram(seed=None) -> bytearray:
    if seed is None:
        return bytearray(W * H * 2)
    return bytearray(random.Random(seed).randbytes(W * H * 2))


def _put(vram, x, y, words):
    """halfwords written FLAT from (x, y): a run past x = 1023 continues on line y + 1."""
    struct.pack_into("<%dH" % len(words), vram, 2 * (y * W + x), *words)


def _hw(vram, i):
    return struct.unpack_from("<H", vram, 2 * i)[0]


def _ref(vram, tpage, clut) -> bytes:
    """The statement, texel by texel: no shared code with the kit's decode."""
    tx, ty, depth = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256, (tpage >> 7) & 3
    cx, cy = (clut & 0x3F) * 16, (clut >> 6) & 0x1FF
    out = bytearray()
    for v in range(256):
        for u in range(256):
            if depth == 1:
                i = (_hw(vram, (ty + v) * 1024 + tx + u // 2) >> (8 * (u & 1))) & 0xFF
            else:
                i = (_hw(vram, (ty + v) * 1024 + tx + u // 4) >> (4 * (u & 3))) & 0xF
            w = _hw(vram, cy * 1024 + cx + i)
            out += bytes(((w & 0x1F) << 3, ((w >> 5) & 0x1F) << 3, ((w >> 10) & 0x1F) << 3, 255 if w else 0))
    return bytes(out)


def _texel(img, u, v):
    o = 4 * (v * 256 + u)
    return tuple(img[o:o + 4])


def _tpage(tx, ty, depth, abr=0):
    return (tx & 0xF) | ((ty & 1) << 4) | ((abr & 3) << 5) | ((depth & 3) << 7)


def _clut(x16, y):
    return (y << 6) | (x16 & 0x3F)


# ------------------------------------------------------------------------------------------- the codec
def test_the_codec_is_the_shift_with_alpha_zero_only_for_0x0000():
    for w in range(0x10000):
        r, g, b, a = T.memoria_rgba(w)
        assert (r, g, b) == T.direct15_split(w)[:3], "the 15bpp lane's SHIFT form, channel for channel"
        assert a == (0 if w == 0 else 255)
    assert T.memoria_rgba(0x0000) == (0, 0, 0, 0)
    assert T.memoria_rgba(0x8000) == (0, 0, 0, 255), "STP set, RGB 0: an opaque black texel, not a hole"
    assert T.memoria_rgba(0x7FFF) == (248, 248, 248, 255), "white reads 248"
    assert T.memoria_rgba(0x001F) == (248, 0, 0, 255) and T.memoria_rgba(0x03E0) == (0, 248, 0, 255)
    assert T.memoria_rgba(0x7C00) == (0, 0, 248, 255)
    for bad in (-1, 0x10000):
        with pytest.raises(ValueError):
            T.memoria_rgba(bad)


def test_control_the_creatures_display_codec_differs():
    assert T.bgr555_rgba(0x7FFF) == (255, 255, 255, 255) != T.memoria_rgba(0x7FFF)
    differ = sum(T.bgr555_rgba(w) != T.memoria_rgba(w) for w in range(0x10000))
    assert differ > 0x10000 // 2, "the * 255 // 31 scale differs from << 3 on most words"
    vram = _vram(7)
    tp, cl = _tpage(5, 0, 1), _clut(0x10, 480)
    img = T.vram_page_rgba(vram, tp, cl)
    via_bgr = bytearray()
    for v in range(256):
        for u in range(256):
            i = (_hw(vram, v * 1024 + 320 + u // 2) >> (8 * (u & 1))) & 0xFF
            via_bgr += bytes(T.bgr555_rgba(_hw(vram, 480 * 1024 + 256 + i)))
    assert bytes(via_bgr) != img


# ------------------------------------------------------------------------------------------- the page
def test_an_8bpp_page_through_its_256_entry_clut():
    vram = _vram(1)
    tp, cl = _tpage(3, 1, 1), _clut(0x10, 480)                 # page (192, 256); CLUT (256, 480)
    img = T.vram_page_rgba(vram, tp, cl)
    assert isinstance(img, bytes) and len(img) == 256 * 256 * 4
    assert img == _ref(vram, tp, cl)
    # one texel by hand: (u 5, v 7) is the HIGH byte of halfword (192 + 2, 256 + 7)
    _put(vram, 194, 263, [0xAB12])
    _put(vram, 256 + 0xAB, 480, [0x7FFF])
    _put(vram, 256 + 0x12, 480, [0x0000])
    img = T.vram_page_rgba(vram, tp, cl)
    assert _texel(img, 5, 7) == (248, 248, 248, 255)
    assert _texel(img, 4, 7) == (0, 0, 0, 0), "the low byte is the even texel; 0x0000 is the hole"


def test_a_4bpp_page_through_its_16_entry_clut_low_nibble_first():
    vram = _vram(2)
    tp, cl = _tpage(9, 0, 0), _clut(0x21, 300)                 # page (576, 0); CLUT (528, 300)
    img = T.vram_page_rgba(vram, tp, cl)
    assert img == _ref(vram, tp, cl)
    _put(vram, 528, 300, [0x0000, 0x8000, 0x7FFF, 0x001F])
    _put(vram, 576 + 10, 9, [0x3210])                          # texels u 40..43 of row 9: nibbles 0, 1, 2, 3
    img = T.vram_page_rgba(vram, tp, cl)
    assert [_texel(img, u, 9) for u in range(40, 44)] == [
        (0, 0, 0, 0), (0, 0, 0, 255), (248, 248, 248, 255), (248, 0, 0, 255)]


def test_page_row_0_is_vram_line_ty_with_no_flip():
    vram = _vram()
    tp, cl = _tpage(2, 1, 1), _clut(0, 500)
    _put(vram, 0, 500, [0, 0x7FFF])
    _put(vram, 128, 256, [0x0101] * 128)                       # VRAM line TY: every texel index 1
    img = T.vram_page_rgba(vram, tp, cl)
    assert _texel(img, 0, 0) == _texel(img, 255, 0) == (248, 248, 248, 255)
    assert _texel(img, 0, 1) == _texel(img, 0, 255) == (0, 0, 0, 0)


def test_an_8bpp_page_near_x_1024_spills_into_the_next_line():
    vram = _vram()
    tp, cl = _tpage(15, 0, 1), _clut(0, 400)                   # page (960, 0): 128 halfwords per row
    _put(vram, 0, 400, [0, 0x7FFF, 0x001F])
    _put(vram, 960, 20, [0x0101] * 64)                         # line 20's own halfwords 960..1023
    _put(vram, 0, 21, [0x0202] * 64)                           # the flat continuation: line 21's 0..63
    img = T.vram_page_rgba(vram, tp, cl)
    assert img == _ref(vram, tp, cl)
    assert all(_texel(img, u, 20) == (248, 248, 248, 255) for u in range(128))
    assert all(_texel(img, u, 20) == (248, 0, 0, 255) for u in range(128, 256)), \
        "texels 128..255 of row 20 read line 21's first halfwords -- flat, not wrapped to x 0 of line 20"
    # a 4bpp page at the same x fits its line exactly (64 halfwords): nothing spills
    _put(vram, 960, 20, [0x1111] * 64)                         # every nibble 1
    _put(vram, 0, 21, [0x2222] * 64)                           # would read as red if it spilled
    img4 = T.vram_page_rgba(vram, _tpage(15, 0, 0), cl)
    assert img4 == _ref(vram, _tpage(15, 0, 0), cl)
    assert all(_texel(img4, u, 20) == (248, 248, 248, 255) for u in range(256))


def test_past_vrams_end_raises_as_memorias_index_out_of_range():
    vram = _vram(3)
    with pytest.raises(T.TextureError, match="IndexOutOfRange"):
        T.vram_page_rgba(vram, _tpage(15, 1, 1), _clut(0, 0))  # line 511 spills past the last halfword
    assert len(T.vram_page_rgba(vram, _tpage(15, 1, 0), _clut(0, 0))) == 256 * 256 * 4, "4bpp fits"
    assert len(T.vram_page_rgba(vram, _tpage(14, 1, 1), _clut(0, 0))) == 256 * 256 * 4, "TX 896 fits"
    # a CLUT at (1008, 511) holds 16 entries before VRAM's end: only an index it USES past them raises
    last = _clut(63, 511)
    page = _tpage(4, 0, 1)
    for v in range(256):
        _put(vram, 256, v, [0x0F0F] * 128)                     # page (256, 0): every index 15
    ok = T.vram_page_rgba(vram, page, last)
    assert ok == _ref(vram, page, last)
    _put(vram, 256 + 3, 200, [0x100F])                         # one texel's index 16
    with pytest.raises(T.TextureError, match="IndexOutOfRange"):
        T.vram_page_rgba(vram, page, last)


@pytest.mark.parametrize("depth", (2, 3))
def test_depth_2_and_3_are_refused_never_decoded(depth):
    with pytest.raises(ValueError, match="grey placeholder") as e:
        T.vram_page_rgba(_vram(), _tpage(8, 1, depth), _clut(0, 0))
    assert not isinstance(e.value, T.TextureError), \
        "a 15bpp binding reaching the decode is a planner bug, not a decode_error the look would grey"


def test_the_key_ignores_abr_and_the_clut_flag_bit_as_memorias_texture_key_does():
    vram = _vram(4)
    tp, cl = _tpage(6, 0, 1), _clut(0x05, 470)
    img = T.vram_page_rgba(vram, tp, cl)
    assert T.vram_page_rgba(vram, tp | (3 << 5), cl) == img, "abr is not part of the page"
    assert T.vram_page_rgba(vram, tp | 0xFE00, cl) == img, "bits past 8 are not part of the key"
    assert T.vram_page_rgba(vram, tp, cl | 0x8000) == img, "bit 15 is the key's has-texture flag"
    assert T.vram_page_rgba(vram, tp, _clut(0x05, 471)) != img, "control: the CLUT row moves the page"


def test_the_vram_buffer_kinds_and_size():
    v = core.Vram()
    v.mem[:] = _vram(5)
    tp, cl = _tpage(1, 1, 0), _clut(0x3F, 260)
    a = T.vram_page_rgba(v.mem, tp, cl)
    assert a == T.vram_page_rgba(bytes(v.mem), tp, cl) == T.vram_page_rgba(memoryview(v.mem), tp, cl)
    assert a == _ref(v.mem, tp, cl)
    for bad in (bytes(W * H * 2 - 2), bytes(W * H * 2 + 2)):
        with pytest.raises(ValueError, match="VRAM"):
            T.vram_page_rgba(bad, tp, cl)
    for tp_bad, cl_bad in ((-1, 0), (0x10000, 0), (0, -1), (0, 0x10000)):
        with pytest.raises(ValueError):
            T.vram_page_rgba(v.mem, tp_bad, cl_bad)
