"""The summon viewing export's LOOK (R5c): textured props. Synthetic only -- every VRAM, CLUT and packet here
is built by the test; no DLL, no game byte, no install, no SCRATCH.

CI item 1 (S2), THE MEMORIA CODEC and THE PAGE IMAGE: ``texture.vram_page_rgba`` decodes a whole 256x256 page
from a whole VRAM the way Memoria's texture cache does (flat ``(TY + y) * 1024 + TX + x`` halfword addressing
at 4/8bpp, a 16/256-entry CLUT at ``x = (clut & 0x3F) * 16``, ``y = clut >> 6``, each 5-bit channel ``<< 3``,
alpha 0 only for ``0x0000``), checked against a slow per-texel reference written from that statement alone.
The control: the creature's ``bgr555_rgba`` display codec must differ.

R5c S3, THE PLAN (``summons.view.look``), on synthetic worlds this file builds (``tests/_props_synth`` GEOMs placed
by the kit, their packets dressed here with pages, CLUTs, uv, colours and blend bits from the PSX layout written
again here, a VRAM log of synthetic pages):

* item 2, ``packet_look``: the FT3 / FT4 / GT3 / GT4 / F3 / F4 / G3 / G4 word layouts, the raw and semi bits, the
  abr from the tpage, the CLUT 0 at 15bpp;
* item 3, THE EXACT-TIE LAW: a packet 1 px off stays in ``Draw.ties`` and leaves the exact set; the face's modal is
  its exact draws';
* item 4, THE MODAL LAW and THE GREY LAW: the modal and its tie-break, arena order not capture order, never drawn
  and inexact-only faces unbound, every 15bpp route grey and named, a page past VRAM's end grey (``decode_error``),
  raw / modulated material keys and scales, THE ARITY RULE, THE KNEE -- and THE GATE-EXACT FALLBACK with its ALIAS
  RULE;
* item 5, THE DRAWN-CLASS LAW and THE WALK STATE on hand-built prim streams, with the own-abr and gap-word controls;
* item 6, the settings: PLAY_PARAM pinned against a literal copy, play_settings, Ark's swap, the scale table;
* item 7, THE SUB LAW (its only exercise besides BLENDER-R: no face on the nine is SUB-modal);
* item 10, the frozen counts;
* item 15, the mutation sweep: copies of ``look.py`` with one rule broken, each caught by the check named for it.

R5c S4, THE GLB: items 8 (THE FIRST-KEY LAW), 9 (the glb read back) and 12 (the CLI, ``--no-look``; from S6 the
look is the export's default and S4's temporary ``--look`` is gone).

R5c S5, THE SIDECAR (item 11): props v1 and v2 validate; v2 requires its look and ``draws.with_polys`` / ``written`` /
``off_keys``; a newer props or look version says "update the add-on", a v1 block holding a look is refused; every
malformed ``props.look`` field is refused, ``fade`` / ``fold`` validated when present; THE GAMMA CAST's view
transform is the validator's; THE DISCLOSURE SWAP and the look's disclosures each only where its count is; THE
SIGHTINGS (a binding's span, face-draws and frozen count over every face-draw the game drew it on, a sighting before
the frame judged once decoded); THE FLAG RULE's count; the sweep's mutants of look.py, props.py and manifest.py.

R5c S8, THE FADE LAW (item 13); R5c S9, THE FOLD WEIGHT LAW (item 14): a culled bowtie the plugin draws where it faces
the camera and culls where it turns away is a fold quad -- its second triangle on a double-sided ``|fold`` twin on a
copy of c3, one target collapsing it onto c1, weights STEP 0 / 1 by the draw's tie; a B-only quad weight 0 throughout; a
mirrored track folds on its own mesh; an exploded family and a plain one with snapshot targets plan no fold (counted,
disclosed, the cast written) and ``_family_mesh`` handed one directly names its refusal; their mutants.
S5's review pinned what that left open: each clause of THE SIGHTINGS (a packet of ANOTHER binding at a wearing face's
corners is no sighting, THE ALIAS RULE, the exact ties only the union keeps), THE FLAG RULE's view test (a face behind
the eye, a face off the plane), THE GAMMA CAST's untextured half, disclosures 14 and 15's second branches, every drawn
class named, and the look block's counts held against each other -- each with its mutant.
"""
from __future__ import annotations

import functools
import hashlib
import importlib.util
import io
import json
import math
import random
import re
import struct
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest

from ff9mapkit import cli
from ff9mapkit.models import _gltf_io
from ff9mapkit.models import gltf as G
from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.sfxhost import core
from ff9mapkit.summons import render_target as RT
from ff9mapkit.summons import texture as T
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import cast as CAST
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import gte
from ff9mapkit.summons.view import look as L
from ff9mapkit.summons.view import manifest as MAN
from ff9mapkit.summons.view import props as P
from ff9mapkit.summons.view import vram as V
from tests import _props_synth as PS
from tests import test_summon_view_props_export as TX
from tests import test_summon_view_props_identify as TI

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


# ============================================================================ R5c S3: THE PLAN (look.py)
ROWS = 8
CAMS = PS.cams(ROWS)
IDENT = PS.IDENT
#: the PSX polygon layout, written again here (never look.py's): code & 0xFC -> (xy words, uv words, colour words)
_LAY = {0x20: ((1, 2, 3), (), (0,)), 0x24: ((1, 3, 5), (2, 4, 6), (0,)), 0x28: ((1, 2, 3, 4), (), (0,)),
        0x2C: ((1, 3, 5, 7), (2, 4, 6, 8), (0,)), 0x30: ((1, 3, 5), (), (0, 2, 4)),
        0x34: ((1, 4, 7), (2, 5, 8), (0, 3, 6)), 0x38: ((1, 3, 5, 7), (), (0, 2, 4, 6)),
        0x3C: ((1, 4, 7, 10), (2, 5, 8, 11), (0, 3, 6, 9))}
#: the corners of a body ``_props_synth.packet`` built (its own three codes)
_PS_XY = {0x24: (1, 3, 5), 0x2C: (1, 3, 5, 7), 0x38: (1, 3, 5, 7)}
#: two 4bpp pages at VRAM (512, 0) and (576, 0), two CLUTs on row 480, a 15bpp page past BLUR_X, and an 8bpp page
#: at TX 960, TY 256 that runs past VRAM's end (Memoria's IndexOutOfRange)
TPA, TPB = _tpage(8, 0, 0), _tpage(9, 0, 0)
CLA, CLB = _clut(0, 480), _clut(1, 480)
TP15 = _tpage(10, 1, 2)
TP_PAST = _tpage(15, 1, 1)


def _pk(code, pts, *, uv=(), clut=0, tpage=0, rgb=((128, 128, 128),)):
    """A packet body of polygon ``code`` (its semi / raw bits included) at ``pts``: uv per corner with the CLUT and
    tpage halves, a colour per colour word (a flat packet's one, a gouraud packet's per corner)."""
    xy, uvw, colw = _LAY[code & 0xFC]
    w = [0] * (max(xy + uvw + colw) + 1)
    for k, (x, y) in zip(xy, pts):
        w[k] = (x & 0xFFFF) | (y & 0xFFFF) << 16
    for j, k in enumerate(uvw):
        u, v = uv[j]
        w[k] = u | v << 8 | (clut if j == 0 else tpage if j == 1 else 0) << 16
    for j, k in enumerate(colw):
        r, g, b = rgb[min(j, len(rgb) - 1)]
        w[k] = (w[k] & 0xFF000000) | r | g << 8 | b << 16
    w[0] = (w[0] & 0xFFFFFF) | code << 24
    return struct.pack("<%dI" % len(w), *w)


def _s16(v):
    return v - 0x10000 if v & 0x8000 else v


def _corners(body):
    w = struct.unpack("<%dI" % (len(body) // 4), body)
    return [(_s16(w[k] & 0xFFFF), _s16(w[k] >> 16)) for k in _PS_XY[body[3]]]


def _uv(k, n=4):
    u, v = 16 * (k % 8), 16 * (k // 8)
    return ((u, v), (u + 15, v), (u, v + 15), (u + 15, v + 15))[:n]


def _col(g, k, j=0):
    return ((37 * k + 11 * j + 60 * g + 40) % 200 + 30, (53 * k + 29 * j + 20) % 180 + 40, (71 * k + 7 * j) % 160 + 60)


def _paint(blob, bases, colour=_col):
    """The container with each face's STORED colour set: a flat face's ``rgb``, a gouraud face's colour-pool words,
    in ``iter_primitives`` order (the family's face index)."""
    from ff9mapkit.summons import container as EC
    out = bytearray(blob)
    for gi, base in enumerate(bases):
        g = EC.parse_geom(bytes(out), base)
        k = 0
        for m in g.meshes:
            off = g.base + m.p_primitives
            for t, (name, _c, stride, _cc, _nv, _nuv, ncol, has_rgb) in enumerate(EC.PRIM_TYPES):
                f = EC.PRIM_FIELDS[name]
                for _ in range(m.counts[t]):
                    if has_rgb:
                        out[off + f["rgb"]:off + f["rgb"] + 3] = bytes(colour(gi, k, 0))
                    if ncol:
                        for j, o in enumerate(f["col"]):
                            at = g.base + m.p_colors + 4 * struct.unpack_from("<H", out, off + o)[0]
                            out[at:at + 3] = bytes(colour(gi, k, j))
                    k += 1
                    off += stride
    return bytes(out)


def _rand_words(seed, n):
    rnd = random.Random(seed)
    return struct.pack("<%dH" % n, *(rnd.randrange(1, 0x10000) for _ in range(n)))


#: the base VRAM log: pages A and B (64 x 64 halfwords each), CLUTs A and B (16 entries, no 0x0000), and a source
#: strip at (700, 100) a DR_MOVE can copy from
BASE_OPS = ((-1, "load", (512, 0, 64, 64, 0, 0), _rand_words(1, 64 * 64)),
            (-1, "load", (576, 0, 64, 64, 0, 0), _rand_words(2, 64 * 64)),
            (-1, "load", (0, 480, 16, 1, 0, 0), _rand_words(3, 16)),
            (-1, "load", (16, 480, 16, 1, 0, 0), _rand_words(4, 16)),
            (-1, "load", (700, 100, 8, 32, 0, 0), _rand_words(5, 8 * 32)))


def _set_vram(cap, ops=BASE_OPS):
    """The capture's VRAM log (each load an upload; a DR_MOVE none), and its sha per row the replay's (G5b's own)."""
    up, vops = [], []
    for seq, (row, kind, args, data) in enumerate(ops):
        u = -1
        if data is not None:
            u = len(up)
            up.append(data)
        vops.append((seq, row, "init" if row < 0 else "update", kind, args, -1, u))
    cap.uploads, cap.vram_ops = up, vops
    cap.vram_sha = V.replay(cap)
    return cap


class World:
    """GEOMs (``_props_synth``), their stored colours painted (:func:`_paint`), drawn row by row: each draw's faces
    through the plugin's integer GTE, every packet dressed here (``dress(face, corners, row)`` -> a body, a list of
    bodies -- prims around it included -- or None: not drawn)."""

    def __init__(self, meshes):
        self.w = TI.World(meshes)
        self.w.blob = _paint(self.w.blob, self.w.bases)
        self.w.records = [PS.record(self.w.blob, b, enc=PS.enc_of(self.w.blob, b)) for b in self.w.bases]
        self.layout = defaultdict(list)

    def draw(self, row, g, dress, *, t=(0, 0, 0), r9=IDENT, pre=()):
        pos = [v[:3] for v in P.record_positions(self.w.records[g])]
        bodies = PS.draw_packets(CAMS[row], [(r9, t)], pos, self.w.faces(g))
        out = list(pre)
        for k, b in enumerate(bodies):
            got = dress(k, _corners(b), row)
            out.extend(got if isinstance(got, list) else [got] if got is not None else [])
        self.layout[row] += [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t, r9), "slots": [(g + 1, g)]}, {"packets": out}]
        return self

    def creature(self, *rows):
        """The summon's creature block (``nb`` identity bones) in front of ``rows``' draws."""
        for row in rows:
            self.layout[row][:0] = [{"gap": PS.SEPARATOR}, {"creature": True}]
        return self

    def cap(self, *, effect=211, emit="arena", ops=BASE_OPS, nb=0):
        return _set_vram(PS.arena_cast(self.w.blob, self.w.records, dict(self.layout), n=ROWS, effect=effect,
                                       emit=emit, nb=nb), ops)


def _plan_args(cap):
    """``(cap, placement, tracks, key frames)``: what ``look.plan`` takes before its keywords."""
    pl = P.place(cap)
    frames = [k.frame for k in CAM.camera_track(cap.camera)[0]]
    return cap, pl, P.tracks(pl, frames), frames


def _plan(cap, *, effect=211, mod=L, **kw):
    _cap, pl, trs, frames = _plan_args(cap)
    return pl, trs, mod.plan(cap, pl, trs, frames, effect=effect, **kw)


def _faces(w, pl, lp, g):
    return lp.faces[P.family_index(pl.families)[(w.w.bases[g], False)]]


def _tex(tpage=TPA, clut=CLA, code=0x2C, n=4):
    """A dress: every face textured on ``tpage`` / ``clut`` at its own uv, its stored colour."""
    def f(k, pts, row):
        return _pk(code, pts, uv=_uv(k, n), clut=clut, tpage=tpage, rgb=(_col(0, k),))
    return f


def _ring(count=6, kind="FT4", **kw):
    return PS.ring(count, kind=kind, no_cull=True, **kw)


def _vram_at(cap, row):
    got = {}

    def on_row(r, vram):
        if r == row:
            got["mem"] = bytes(vram.mem)
    V.replay(cap, on_row=on_row)
    return got["mem"]


# ---------------------------------------------------------------------------------------------- item 2
@pytest.mark.parametrize("code, tex, gour", [(0x20, False, False), (0x24, True, False), (0x28, False, False),
                                             (0x2C, True, False), (0x30, False, True), (0x34, True, True),
                                             (0x38, False, True), (0x3C, True, True)])
@pytest.mark.parametrize("bits", (0, 1, 2, 3))
def test_packet_look_reads_every_polygon_layout(code, tex, gour, bits):
    check_packet_layout(L, code, tex, gour, bits)


def check_packet_layout(M, code=0x3C, tex=True, gour=True, bits=3):
    n = len(_LAY[code][0])
    pts = [(10 + 7 * j, 20 - 3 * j) for j in range(n)]
    uv = [(16 * j + 1, 200 - j) for j in range(n)] if tex else ()
    rgb = [(10 + j, 100 + j, 200 + j) for j in range(n)] if gour else [(9, 8, 7)]
    tp = _tpage(5, 1, 1, abr=2)
    lk = M.packet_look(_pk(code | bits, pts, uv=uv, clut=0x7AB1, tpage=tp, rgb=rgb))
    assert lk is not None and lk.code == code | bits
    assert (lk.textured, lk.gouraud, lk.semi) == (tex, gour, bool(bits & 2))
    assert lk.raw == (tex and bool(bits & 1)), "raw is a textured prim's bit alone"
    assert lk.colours == (tuple(rgb) if gour else (rgb[0],) * n), "flat: word 0 at every corner (THE ARITY RULE)"
    if tex:
        assert lk.uv == tuple(uv) and lk.clut == 0x7AB1 and lk.tpage == tp
        assert lk.depth == 1 and lk.abr == 2 and lk.binding == (tp & 0x19F, 0x7AB1)
    else:
        assert lk.uv == () and lk.depth == -1 and lk.abr == -1 and lk.binding is None
    assert P.packet_corners(_pk(code | bits, pts, uv=uv)) == tuple(pts), "the layout here is props' too"


def test_packet_look_15bpp_binding_reads_no_clut_and_other_codes_carry_no_look():
    pts = [(0, 0), (9, 0), (0, 9), (9, 9)]
    lk = L.packet_look(_pk(0x2C, pts, uv=_uv(0), clut=0x1234, tpage=TP15))
    assert lk.depth == 2 and lk.binding == (TP15 & 0x19F, 0) and lk.clut == 0x1234, "a 15bpp page reads no palette"
    assert L.packet_look(_pk(0x2C, pts, uv=_uv(0), clut=0x1234, tpage=TP15 | 0xFE60)).binding == (TP15 & 0x19F, 0)
    blur = bytearray(_pk(0x2C, pts, uv=_uv(0), tpage=TPA))
    for c in (0x44, 0x48, 0x4C, 0x40, 0x64, 0xE1):
        blur[3] = c
        assert L.packet_look(bytes(blur)) is None
    assert L.packet_look(_pk(0x3C, pts, uv=_uv(0), tpage=TPA)[:-4]) is None, "a body too short for its layout"
    assert L.packet_look(b"\x00\x00") is None


# ---------------------------------------------------------------------------------------------- item 3
def _nudged(pts):
    return [(x + 1, y) for x, y in pts]


def _nudge_world():
    w = World([_ring()])
    for row in range(1, 7):
        def dress(k, pts, r):
            if k == 0 and r <= 3:                       # rows 1-3: face 0 on page B, one pixel right
                return _pk(0x2C, _nudged(pts), uv=_uv(9), clut=CLB, tpage=TPB, rgb=(_col(0, 0),))
            return _tex()(k, pts, r)
        w.draw(row, 0, dress)
    return w


def check_exact_tie_law(M):
    w = _nudge_world()
    cap = w.cap()
    pl, _trs, lp = _plan(cap, mod=M)
    d1 = next(d for d in pl.draws if d.row == 1)
    assert 0 in d1.ties and set(M.exact_ties(cap, pl, d1)) == set(d1.ties) - {0}, \
        "within 1 px it ties; it is not exact"
    f0 = _faces(w, pl, lp, 0)[0]
    assert f0.kind == "vram" and f0.binding == (TPA & 0x19F, CLA) and f0.uv == _uv(0), \
        "three 1 px draws on page B lose to three exact draws on page A (over all ties the earliest row wins: B)"
    assert lp.counts["face_draws"]["inexact"] == 3 and lp.counts["faces"]["fallback"] == 0
    assert lp.counts["face_draws"]["off_modal"]["binding"] == 0, "an inexact draw is never off-modal evidence"


def test_the_exact_tie_law_a_packet_one_px_off_stays_tied_but_never_binds():
    check_exact_tie_law(L)


# ---------------------------------------------------------------------------------------------- item 4
def _two_pages(first_b=1, nb=1, na=3):
    """Face 0 drawn ``nb`` times on page B (from row ``first_b``) and ``na`` times on page A; the rest on page A."""
    w = World([_ring()])
    rows_b = set(range(first_b, first_b + nb))
    for row in range(1, 1 + na + nb):
        def dress(k, pts, r):
            if k == 0 and r in rows_b:
                return _pk(0x2C, pts, uv=_uv(9), clut=CLB, tpage=TPB, rgb=(_col(0, 0),))
            return _tex()(k, pts, r)
        w.draw(row, 0, dress)
    return w


def check_modal(M):
    w = _two_pages(first_b=1)                           # B on row 1, then A on rows 2-4
    pl, _trs, lp = _plan(w.cap(), mod=M)
    f0 = _faces(w, pl, lp, 0)[0]
    assert f0.binding == (TPA & 0x19F, CLA) and f0.uv == _uv(0), "three against one, the one drawn first"
    om = lp.counts["face_draws"]["off_modal"]
    assert (om["binding"], om["uv"], om["class"]) == (1, 1, 0)
    w2 = _two_pages(first_b=1, nb=2, na=2)              # two on B (rows 1-2) against two on A (rows 3-4)
    pl2, _t, lp2 = _plan(w2.cap(), mod=M)
    assert _faces(w2, pl2, lp2, 0)[0].binding == (TPB & 0x19F, CLB), "a tie goes to the earliest key row"


def test_the_modal_law_three_against_one_and_the_earliest_row_breaks_a_tie():
    check_modal(L)


def test_the_modal_reads_arena_order_not_the_order_the_capture_lists_packets():
    w = _two_pages(first_b=2)
    a = _plan(w.cap(emit="arena"))[2]
    b = _plan(w.cap(emit="reversed"))[2]
    assert a.faces == b.faces and a.counts == b.counts and a.images == b.images and a.bindings == b.bindings


def test_never_drawn_and_inexact_only_faces_are_unbound_grey():
    w = World([_ring()])
    for row in range(1, 6):
        def dress(k, pts, r):
            if k == 4:
                return None                             # face 4 is never drawn
            if k == 5:
                return _pk(0x2C, _nudged(pts), uv=_uv(5), clut=CLA, tpage=TPA)   # face 5 only within 1 px
            return _tex()(k, pts, r)
        w.draw(row, 0, dress)
    pl, _trs, lp = _plan(w.cap())
    fs = _faces(w, pl, lp, 0)
    assert fs[4] is L.GREY_FACE and fs[5] is L.GREY_FACE and fs[4].kind == "unbound" and fs[4].grey
    f = lp.counts["faces"]
    assert (f["vram"], f["unbound"], f["inexact_only"], f["fallback"]) == (4, 2, 1, 0)
    assert lp.disclosures[0] == ("2 prop face(s) stay grey placeholders: 2 never drawn exactly (1 of them only "
                                 "within 1 px)")
    assert fs[4].material_key(False) == "cull|unbound|-|-|-|-|-"


def _world_15():
    """Faces 0-1 on the 15bpp page TP15, face 2 on the same page at the RESERVED depth 3 (handled like 15bpp), the
    rest on page A."""
    w = World([_ring()])
    pages = (TP15, TP15, _tpage(10, 1, 3), TPA, TPA, TPA)
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), tpage=pages[k], clut=CLA, rgb=(_col(0, k),)))
    return w


def check_15bpp_grey(M):
    w = _world_15()
    pl, _trs, lp = _plan(w.cap(), effect=999, mod=M)
    fs = _faces(w, pl, lp, 0)
    assert [f.kind for f in fs] == ["15bpp"] * 3 + ["vram"] * 3
    assert all(f.route == "UNMEASURED" and f.grey for f in fs[:3]), "effect 999: no census measures it"
    assert list(lp.images) == [M.IMAGE_NAME % (TPA & 0x19F, CLA)], "no 15bpp page is ever decoded"
    assert lp.counts["routes"] == {"UNMEASURED": 3} and lp.counts["face_draws"]["15bpp"] == 12
    assert fs[0].material_key(True).split("|")[1::4] == ["15bpp", "UNMEASURED"], "the route in place of the CLUT"
    assert lp.disclosures[0] == ("3 prop face(s) stay grey placeholders: 3 15bpp (they sample a page no census "
                                 "measured, not VRAM; R6)")


def test_every_15bpp_face_stays_grey_named_by_its_route_and_no_page_is_decoded():
    check_15bpp_grey(L)


def _reads(*kinds):
    return tuple(RT.Route(page=(640, 256), kind=k, renders=1, frames=(1, 2)) for k in kinds)


@pytest.mark.parametrize("verdict, reads, route", [
    (RT.NEVER_VRAM, ("GENERATED",), "GENERATED"), (RT.NEVER_VRAM, ("BACKGROUND",), "BACKGROUND"),
    (RT.NEVER_VRAM, ("BACKGROUND", "GENERATED"), "GENERATED+BACKGROUND"), (RT.READS_VRAM, ("IMAGE",), "VRAM"),
    (RT.MIXED, ("IMAGE", "GENERATED"), "MIXED"), (RT.UNREAD, (), "UNREAD"), (RT.UNPORTED_VERDICT, (), "UNPORTED"),
    (RT.UNMEASURED, (), "UNMEASURED")])
def test_route_of_names_every_cell_route_verdict(monkeypatch, verdict, reads, route):
    check_route(L, monkeypatch, verdict, reads, route)


def check_route(M, monkeypatch, verdict=RT.NEVER_VRAM, reads=("GENERATED",), route="GENERATED"):
    seen = []

    def stub(effect, cell):
        seen.append((effect, cell))
        return RT.CellRoute(effect, cell, verdict, _reads(*reads), None, (), ())
    monkeypatch.setattr(RT, "cell_route", stub)
    assert M.route_of(227, TP15) == route
    assert seen == [(227, (640, 256))], "the page's origin is the cell"
    assert M.route_of(227, _tpage(5, 1, 2)) == "BLUR", "left of BLUR_X: the blur texture, whatever the census says"
    assert M.route_of(227, _tpage(5, 1, 3)) == "BLUR" and len(seen) == 1, "the reserved depth 3 the same"


def test_route_of_on_the_real_census():
    assert L.route_of(227, _tpage(9, 1, 2)) == "GENERATED", "ef227's (576, 256): the render target"
    assert L.route_of(999, TP15) == "UNMEASURED"


def _world_past():
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), clut=CLA, tpage=TP_PAST if k < 2 else TPA))
    return w


def check_decode_error(M):
    w = _world_past()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs = _faces(w, pl, lp, 0)
    assert fs[0] is M.GREY_FACE and fs[1] is M.GREY_FACE and fs[2].kind == "vram"
    assert lp.counts["guards"]["decode_error"] == 2 and lp.counts["faces"]["unbound"] == 2
    assert list(lp.images) == [M.IMAGE_NAME % (TPA & 0x19F, CLA)]
    assert lp.disclosures[0] == ("2 prop face(s) stay grey placeholders: 2 whose page could not be decoded (past "
                                 "VRAM's end)")


def test_a_page_past_vrams_end_greys_its_faces_and_the_plan_goes_on():
    check_decode_error(L)


def _world_raw():
    w = World([_ring()])
    semi = _tpage(8, 0, 0, abr=1)
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2E | (k == 1), pts, uv=_uv(k), clut=CLA, tpage=semi))
    return w


def check_raw_key(M):
    w = _world_raw()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs = _faces(w, pl, lp, 0)
    raw, mod = fs[1], fs[0]
    assert raw.raw and not mod.raw and (raw.blend, raw.alpha) == (mod.blend, mod.alpha) == ("ADD", 127)
    assert raw.material_key(True).split("|")[3] == "raw" and mod.material_key(True).split("|")[3] == "mod"
    assert raw.material_key(True) != mod.material_key(True), "never one material, never one vertex scale"
    c = lp.settings["color"]
    assert round(M.vscale(c, True, raw.alpha, raw.raw), 3) == 0.996
    assert round(M.vscale(c, True, mod.alpha, mod.raw), 3) == 1.992
    assert lp.counts["guards"]["raw"] == 4


def test_a_raw_and_a_modulated_face_wear_two_materials_at_their_own_scales():
    check_raw_key(L)


def _world_arity():
    w = World([_ring(3, "FT4"), _ring(3, "G4", r0=200, r1=500)])
    for row in range(1, 5):
        # flat FT4 faces drawn GOURAUD (GT4), gouraud G4 faces drawn FLAT (FT4) -- every packet's colour not stored
        w.draw(row, 0, lambda k, pts, r: _pk(0x3C, pts, uv=_uv(k), clut=CLA, tpage=TPA,
                                             rgb=[(9 * j + 20, 30, 40) for j in range(4)]))
        w.draw(row, 1, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), clut=CLA, tpage=TPA, rgb=((50, 60, 70),)),
               t=(1500, 0, 0))
    return w


def check_arity(M):
    w = _world_arity()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fi = P.family_index(pl.families)
    flat, gour = fi[(w.w.bases[0], False)], fi[(w.w.bases[1], False)]
    assert lp.stored[flat] == [(_col(0, k),) * 4 for k in range(3)], "a flat face: its one colour at every corner"
    assert lp.stored[gour] == [tuple(_col(1, k, j) for j in range(4)) for k in range(3)], "a gouraud face: its words"
    assert lp.counts["face_draws"]["arity_mismatch"] == 24 == lp.counts["face_draws"]["exact"]
    assert any("another colour arity" in s for s in lp.disclosures)


def test_the_arity_rule_the_face_writes_its_own_stored_colours():
    check_arity(L)


def test_the_knee():
    cols = [(255, 255, 255), (32, 32, 32), (255, 255, 255), (32, 32, 32)]
    assert L.knee(cols, 2.0) > L.KNEE_MAX, "corners straddling saturation at vscale 2"
    assert L.knee(cols, 0.5) <= L.KNEE_MAX, "the same corners at 0.5 stay under the knee"
    assert L.knee([(40, 40, 40)] * 4, 2.0) == 0
    w = World([_ring(4)])
    for row in range(1, 4):
        # face 0 opaque modulated (a_eff 255, x 2.0); face 1 ADD127 (x 1.992); face 2 ADD63 (x 0.988: under the knee);
        # face 3 flat: never
        w.draw(row, 0, lambda k, pts, r: _pk((0x3C, 0x3E, 0x3E, 0x2C)[k], pts, uv=_uv(k), clut=CLA + k,
                                             tpage=_tpage(8, 0, 0, abr=(0, 1, 0, 0)[k]), rgb=cols))
    _pl, _trs, lp = _plan(w.cap(), effect=211)
    assert lp.counts["face_draws"]["knee"] == 6


def _world_twin():
    v, f = _ring(5)
    f = f + [("FT4", f[0][1], True)]                    # face 5: face 0 again, same corners in the same order
    w = World([(v, f)])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: None if k == 5 else _tex()(k, pts, r))   # ONE packet for faces 0 and 5
    return w


def check_fallback(M):
    w = _world_twin()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs = _faces(w, pl, lp, 0)
    d = next(dd for dd in pl.draws if dd.row == 1)
    assert 0 in d.ties and 5 not in d.ties, "Draw.ties claims each packet once"
    assert fs[5].kind == "vram" and fs[5].fallback and fs[5].binding == fs[0].binding and fs[5].uv == fs[0].uv
    assert not fs[0].fallback
    assert lp.counts["faces"]["fallback"] == 1 and lp.counts["face_draws"]["fallback"] == 4


def test_the_gate_exact_fallback_binds_a_face_whose_twin_claimed_the_packet():
    check_fallback(L)


def _world_other_geom():
    """THE OWN-WINDOW RULE's world (the R5c review, Ark's 0x119b4c face 165): GEOM 0 is THE TWIN's ring (face 5 = face 0,
    one packet for both, its own textured one on page A); GEOM 1 is the same ring, drawn FIRST on every row (lower arena
    offsets), its face 0 an UNTEXTURED packet at the very same corners. So two packets sit at face 5's corners on every
    row, one in each draw's window -- the whole-row read took both and the arena offset gave face 5 GEOM 1's."""
    v, f = _ring(5)
    w = World([(v, f + [("FT4", f[0][1], True)]), (v, f)])
    for row in range(1, 5):
        w.draw(row, 1, lambda k, pts, r: _pk(0x28, pts, rgb=((90, 80, 70),)) if k == 0 else _tex()(k, pts, r))
        w.draw(row, 0, lambda k, pts, r: None if k == 5 else _tex()(k, pts, r))
    return w


def check_fallback_own_window(M):
    w = _world_other_geom()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs, other = _faces(w, pl, lp, 0), _faces(w, pl, lp, 1)
    assert other[0].kind == "none" and not other[0].fallback, "GEOM 1's face 0 claims its own untextured packet"
    assert fs[5].fallback and fs[5].kind == "vram" and fs[5].binding == fs[0].binding and fs[5].uv == fs[0].uv, \
        "the face wears its OWN draw's packet, not another GEOM's at the same corners"
    c = lp.counts
    assert c["faces"]["fallback"] == 1 and c["face_draws"]["fallback"] == 4, "one packet per face-draw, never two"
    assert c["face_draws"]["off_modal_fallback"] == {"binding": 0, "uv": 0, "class": 0}


def test_the_own_window_rule_a_fallback_face_wears_its_own_draws_packet_one_per_face_draw():
    check_fallback_own_window(L)


def _turned_away(v, quad, row, t=(0, 0, 0), r9=IDENT):
    scr = P.project(CAMS[row], ((*r9, *t),), [0] * len(v), v)
    return P._cross([scr[c] for c in quad]) < 0


def _world_alias():
    v, f = _ring(5)
    q = f[0][1]
    back = q if _turned_away(v, q, 1) else (q[1], q[0], q[3], q[2])
    assert all(_turned_away(v, back, row) for row in range(1, 5))
    f = f + [("FT4", back, True), ("FT4", back, False)]     # face 5 no-cull turned away (drawn), face 6 culled
    w = World([(v, f)])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: None if k == 6 else _tex()(k, pts, r))
    return w


def check_alias(M):
    w = _world_alias()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs = _faces(w, pl, lp, 0)
    assert fs[5].kind == "vram" and not fs[5].fallback
    assert fs[6] is M.GREY_FACE, "the plugin culls face 6: the packet at its corners is face 5's"


def test_the_alias_rule_a_culled_face_turned_away_is_never_bound_by_another_faces_packet():
    check_alias(L)


def _world_collapsed(live_row=True):
    """A ring of six quads on page A and a seventh quad whose four vertices COINCIDE in the pool (record 0) and spread in
    record 1. Rows 1-2 draw record 0 -- the seventh face COLLAPSED onto one screen point, its packet on the 15bpp page
    -- and row 3 (``live_row``) record 1, the face LIVE on page B."""
    rv, rf = _ring(6)
    n = len(rv)
    w = World([(rv + [(0, 0, -300)] * 4, rf + [("FT4", (n, n + 1, n + 2, n + 3), True)])])
    blob, base = w.w.blob, w.w.bases[0]
    pool = PS.container_positions(blob, base)
    spread = pool[:n] + [(-150, -150, -300), (150, -150, -300), (-150, 150, -300), (150, 150, -300)]
    recs = [w.w.records[0], PS.record(blob, base, enc=PS.enc_of(blob, base), positions=spread)]
    lay = {}
    for row, rec, pos in ((1, 0, pool), (2, 0, pool)) + (((3, 1, spread),) if live_row else ()):
        out = []
        for k, b in enumerate(PS.draw_packets(CAMS[row], [(IDENT, (0, 0, 0))], pos, w.w.faces(0))):
            pts = _corners(b)
            out.append(_pk(0x2C, pts, uv=_uv(k), clut=CLB if rec else CLA, tpage=TPB if rec else TP15,
                           rgb=(_col(0, k),)) if k == 6 else _tex()(k, pts, row))
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TX.M(), "slots": [(4, rec)]}, {"packets": out}]
    return _set_vram(PS.arena_cast(blob, recs, lay, n=ROWS))


def check_collapsed(M):
    """THE COLLAPSED-DRAW RULE: two collapsed 15bpp face-draws (rows 1-2, the earliest) against one live one on page B:
    the face wears page B (the modal over its LIVE draws), the collapsed ones counted and off-modal; a face drawn only
    collapsed keeps its look from them (``collapsed_only``)."""
    cap = _world_collapsed()
    pl, _trs, lp = _plan(cap, mod=M)
    d1 = next(d for d in pl.draws if d.row == 1)
    assert 6 in d1.ties and not M._live(P.packet_corners(cap.prims[d1.ties[6]][2])), "tied, and collapsed"
    (fls,) = lp.faces.values()
    assert fls[6].kind == "vram" and fls[6].binding == (TPB & 0x19F, CLB) and fls[6].uv == _uv(6)
    c = lp.counts
    assert c["face_draws"]["collapsed"] == 2 and c["faces"]["collapsed_only"] == 0 and c["faces"]["15bpp"] == 0
    assert c["face_draws"]["off_modal"]["binding"] == 2
    _pl2, _t2, lp2 = _plan(_world_collapsed(live_row=False), mod=M)
    (fls2,) = lp2.faces.values()
    assert fls2[6].kind == "15bpp" and lp2.counts["faces"]["collapsed_only"] == 1
    assert any("drawn only collapsed" in s for s in lp2.disclosures)


def test_the_collapsed_draw_rule_a_face_wears_the_look_it_was_seen_in():
    check_collapsed(L)


# ---------------------------------------------------------------------------------------------- item 5
def _stream(*rows):
    """A capture-like prim stream: ``rows`` of prim bodies -> an object with ``prims`` [(row, otz, body)]."""
    return SimpleNamespace(prims=[(r, 0, b) for r, bodies in enumerate(rows) for b in bodies])


def _e1(abr, page=0):
    return struct.pack("<I", 0xE1 << 24 | (abr & 3) << 5 | page)


def _e4(target=False):
    return struct.pack("<II", 0xE4 << 24, (256 << 16 | 384) if target else 0)


def _e7():
    return struct.pack("<IIII", 0xE7 << 24, 400 << 16, (8 << 16) | 8, 600 << 16)


_T3 = [(0, 0), (10, 0), (0, 10)]


def _ft3(abr, *, semi=True, clut=CLA, page=8, raw=False):
    return _pk(0x24 | (2 if semi else 0) | (1 if raw else 0), _T3, uv=_uv(0, 3), clut=clut,
               tpage=_tpage(page, 0, 0, abr=abr))


def _f3(semi=True):
    return _pk(0x20 | (2 if semi else 0), _T3)


def own_class(stream):
    """THE CONTROL: each semi prim at its OWN abr's alpha (an untextured one at the walk state's), no batching."""
    out, abr = {}, 0
    for i, (_r, _o, b) in enumerate(stream.prims):
        if b[3] == 0xE1:
            abr = (struct.unpack_from("<I", b)[0] >> 5) & 3
            continue
        lk = L.packet_look(b)
        if lk is None:
            continue
        a = lk.abr if lk.textured else abr
        out[i] = (("SUB" if a == 2 else "ADD"), L.ABR_ALPHA[a]) if lk.semi else ("OPA", 128)
    return out


def gap_word_class(stream, gaps):
    """THE CONTROL: an untextured semi prim's abr read from the E1 word just before it in the arena (``gaps``: prim
    index -> that word, or None) instead of the walk state."""
    out = {}
    for i, (_r, _o, b) in enumerate(stream.prims):
        lk = L.packet_look(b)
        if lk is None or lk.textured or not lk.semi:
            continue
        wd = gaps.get(i)
        a = (wd >> 5) & 3 if wd is not None and wd >> 24 == 0xE1 else 0
        out[i] = ("SUB" if a == 2 else "ADD", L.ABR_ALPHA[a])
    return out


def check_batching(M):
    s = _stream([_e1(0), _ft3(0), _ft3(1)])
    got, _g = M.drawn_classes(s, 211)
    assert (got[1].blend, got[1].alpha) == ("ADD", 63)
    assert (got[2].blend, got[2].alpha) == ("ADD", 63), "abr 1 batched into abr 0's mesh: drawn at 63"
    assert own_class(s)[2] == ("ADD", 127), "CONTROL: the packet's own class differs"


def check_push_and_frame_reset(M):
    for sep in (_e4(True), _e4(False), _e7()):
        got, _g = M.drawn_classes(_stream([_ft3(0), sep, _ft3(1)]), 211)
        assert got[2].alpha == 127, "DR_AREA / DR_MOVE push the meshes: the next prim makes its own"
    got, _g = M.drawn_classes(_stream([_ft3(0)], [_ft3(1)]), 211)
    assert got[1].alpha == 127, "a new frame starts with fresh meshes"


def check_walk_state(M):
    s = _stream([_f3(), _e1(2), _f3(), _ft3(0), _f3(), _f3(semi=False)], [_f3(), _e1(3), _f3()])
    got, g = M.drawn_classes(s, 211)
    assert (got[0].blend, got[0].alpha) == ("ADD", 63) and g["untextured_before_e1"] == 1
    assert (got[2].blend, got[2].alpha, got[2].textured) == ("SUB", 127, False), "E1 abr 2: SUB"
    assert (got[3].blend, got[3].alpha, got[3].textured) == ("ADD", 63, True), "a textured prim reads its own page"
    assert got[4].blend == "SUB", "... and leaves the walk state alone"
    assert (got[5].blend, got[5].alpha) == ("OPA", 128)
    assert got[6].blend == "SUB", "the walk state persists across frames"
    assert (got[8].blend, got[8].alpha) == ("ADD", 31)


def test_the_drawn_class_law_batches_by_key_and_resets_at_a_push_or_a_frame():
    check_batching(L)
    check_push_and_frame_reset(L)


def test_the_walk_state_and_its_gap_word_control():
    check_walk_state(L)
    s = _stream([_e1(2), _f3(), _f3()])
    got, _g = L.drawn_classes(s, 211)
    gap = gap_word_class(s, {1: None, 2: None})                     # the E1 was returned, not left in a gap
    assert all(got[i].blend == "SUB" for i in (1, 2)) and all(gap[i][0] == "ADD" for i in (1, 2)), \
        "CONTROL: the gap-word reading misses the walk state's SUB"


def test_stops_black_sprite_draws_subtractive():
    tp = _tpage(7, 1, 2) | (1 << 5)                     # key 0xD78000: page (448, 256) 15bpp, ADD, CLUT 0
    body = _pk(0x2E, [(0, 0), (9, 0), (0, 9), (9, 9)], uv=_uv(0), clut=0, tpage=tp)
    assert L.drawn_classes(_stream([body]), L.EF_STOP)[0][0].blend == "SUB"
    assert L.drawn_classes(_stream([body]), 211)[0][0].blend == "ADD"


def check_mesh_pool(M):
    pre = [_ft3(0, clut=c) for c in range(M.MESH_MAX - 1)]     # 63 keys, pushed by the E4
    rest = [_ft3(0, clut=0x100 + c) for c in range(3)]         # 3 more: the 64th fits, the 65th overflows
    got, g = M.drawn_classes(_stream(pre + [_e4()] + rest + [_ft3(0)]), 211)
    assert len(pre) - 1 in got, "a pushed mesh is drawn"
    assert g["overflow_rows"] == 1 and not any(i in got for i in range(len(pre) + 1, len(pre) + 5)), \
        "the 65th mesh throws out of Update: the unpushed meshes and the rest of the frame are never drawn"
    assert g["overflow_prims"] == 4


def check_vertex_limit(M):
    quads = [_pk(0x2C, [(0, 0), (9, 0), (0, 9), (9, 9)], uv=_uv(0), clut=CLA, tpage=TPA)] * 3501
    got, g = M.drawn_classes(_stream(quads), 211)
    assert g["overflow_rows"] == 1 and not got, "the 3,501st quad passes 14,000 vertices in one mesh"
    got, g = M.drawn_classes(_stream(quads[:3500]), 211)
    assert g["overflow_rows"] == 0 and len(got) == 3500


def test_the_batch_limits_are_memorias():
    check_mesh_pool(L)
    check_vertex_limit(L)


# ---------------------------------------------------------------------------------------------- item 6
#: Memoria's SFX.playParam (SFX.cs:29-542), every non-zero entry -- a literal copy, never derived from look.py
PLAY_PARAM_COPY = {
    0: 5, 2: 5, 4: 4, 6: 4, 7: 5, 11: 0x40000003, 14: 3, 26: 3, 42: 0x40000003, 56: 3, 57: 0x40000000, 62: 4, 70: 5,
    71: 5, 72: 5, 76: 0x40000000, 77: 4, 78: 3, 79: 3, 86: 0x20000000, 125: 3, 127: 3, 134: 5, 140: 3,
    150: 0x40000008, 151: 4, 152: 4, 159: 5, 178: 0x40000000, 179: 2, 184: 0x40000000, 186: 0x40000000, 188: 1,
    205: 0x40000000, 211: 0x40000000, 212: 5, 213: 5, 214: 5, 218: 4, 219: 4, 220: 4, 227: 1, 228: 2,
    231: 0x40000004, 233: 0x40000000, 237: 0x40000000, 381: 0x40000009, 406: 1, 420: 5, 421: 0x40000000, 424: 1,
    446: 0x40000002, 447: 0x40000000, 490: 0x10000002, 502: 0x40000000, 510: 0x40000000}


def test_play_param_is_pinned_against_a_literal_copy():
    assert L.PLAY_PARAM == PLAY_PARAM_COPY and L.PLAY_PARAM_LEN == 511 and L.PLAY_BITS == 0x3000000F


@pytest.mark.parametrize("effect, want", [
    (227, (0, 2, 0, 0)), (179, (1, 2, 0, 0)), (381, (0, 1, 0, 0)), (211, (2, 2, 0, 0)), (86, (2, 2, 1, 0)),
    (490, (1, 2, 0, 1)), (0, (0, 0, 0, 0)), (150, (2, 1, 0, 0)), (1, (2, 2, 0, 0)), (511, (0, 0, 0, 0)),
    (999, (0, 0, 0, 0))])
def test_play_settings(effect, want):
    check_settings(L, effect, want)


def check_settings(M, effect=511, want=(0, 0, 0, 0)):
    s = M.play_settings(effect)
    assert (s["sub_order"], s["col_intensity"], s["col_threshold"], s["add_order"]) == want
    if effect >= 511:
        assert s == M.play_settings(M.FIRE_MULTI), "SFX.Play plays an id past the table as Fire__Multi"


def test_play_settings_refuses_a_negative_id():
    with pytest.raises(L.LookError):
        L.play_settings(-1)


def check_ark_swap(M):
    assert [M.sub_order_at(381, f) for f in (0, 1003, 1004, 1192, 1193, 1700)] == [0, 0, 2, 2, 0, 0]
    assert [M.sub_order_at(227, f) for f in (0, 1004, 1193)] == [0, 0, 0]
    assert [M.sub_order_at(447, f) for f in (0, 1004)] == [2, 2], "Ark__Short keeps its own"


def test_arks_sub_order_swaps_mid_cast():
    check_ark_swap(L)


def test_the_scale_table():
    want = {(True, 128): 2.000, (True, 127): 1.992, (True, 63): 0.988, (True, 31): 0.486,
            (False, 128): 1.004, (False, 127): 0.996, (False, 63): 0.494, (False, 31): 0.243}
    for (tex, a), v in want.items():
        assert round(L.vscale(2.0, tex, a, False), 3) == v
        assert round(L.vscale(1.5, tex, a, False), 6) == round(0.75 * L.vscale(2.0, tex, a, False), 6)
    assert round(L.vscale(2.0, True, 127, True), 3) == 0.996, "a RAW textured prim keeps the mesh alpha"
    assert L.COLOR_DATA == (1.0, 1.5, 2.0) and L.ABR_ALPHA == (63, 127, 127, 31) and L.THRESHOLD == (0.0295, 0.05)


def check_settings_block(M):
    w = World([_ring()])
    for row in range(1, 4):
        w.draw(row, 0, _tex())
    cap = w.cap()
    for effect, color, thr, swaps in ((381, 1.5, 0.0295, [[1004, 2], [1193, 0]]), (86, 2.0, 0.05, []),
                                      (211, 2.0, 0.0295, [])):
        _pl, _trs, lp = _plan(cap, effect=effect, mod=M)
        st = lp.settings
        assert (st["color"], st["threshold"], st["sub_swaps"]) == (color, thr, swaps)
        assert lp.block()["settings"] == st


def test_the_plans_settings_block():
    check_settings_block(L)


# ---------------------------------------------------------------------------------------------- item 7
def _sub_world(sub_rows, *, rows=range(1, 7), off_rows=()):
    """G0: untextured G4 faces, semi at the walk state's abr 1; face 0 drawn SUB (an E1 abr 2 around it) on
    ``sub_rows``; face 1 drawn SUB on ``off_rows``."""
    w = World([_ring(4, "G4")])
    for row in rows:
        def dress(k, pts, r):
            body = _pk(0x3A, pts, rgb=[_col(0, k, j) for j in range(4)])
            if (k == 0 and r in sub_rows) or (k == 1 and r in off_rows):
                return [_e1(2), body, _e1(1)]
            return body
        w.draw(row, 0, dress, pre=[_e1(1)])
    return w


def check_sub_first(M):
    w = _sub_world(range(1, 6))
    pl, _trs, lp = _plan(w.cap(effect=227), effect=227, mod=M)
    f0 = _faces(w, pl, lp, 0)[0]
    assert (f0.blend, f0.sub) == ("SUB", "first"), "ef227 flushes SUB first"
    assert lp.counts["sub"]["faces_first"] == 1 and lp.counts["sub"]["minority"] == 0


def check_sub_after(M):
    w = _sub_world(range(1, 6))
    pl, _trs, lp = _plan(w.cap(effect=211), effect=211, mod=M)
    f0 = _faces(w, pl, lp, 0)[0]
    assert (f0.blend, f0.sub) == ("SUB", "after"), "Memoria's default order: SUB last"
    assert f0.material_key(True).endswith("|after") and lp.counts["sub"]["faces_after"] == 1


def test_the_sub_law_first_and_after():
    check_sub_first(L)
    check_sub_after(L)


def test_the_sub_law_majority_and_its_minority(monkeypatch):
    monkeypatch.setattr(L, "ARK_SUB_SWAP", ((3, 2), (100, 0)))     # Ark's swap moved onto this world's frames
    w = _sub_world(range(1, 7))
    pl, _trs, lp = _plan(w.cap(effect=381), effect=381)
    assert _faces(w, pl, lp, 0)[0].sub == "after", "rows 2-6 (frames 3-7) sub-last: five of six"
    assert lp.counts["sub"]["minority"] == 1, "row 1 (frame 2) is sub-first: the minority"


def check_sub_off_modal(M):
    w = _sub_world((), off_rows=(4,))
    pl, _trs, lp = _plan(w.cap(effect=227), effect=227, mod=M)
    f1 = _faces(w, pl, lp, 0)[1]
    assert (f1.blend, f1.alpha, f1.sub) == ("ADD", 127, None)
    assert lp.counts["sub"]["off_modal"] == {"face_draws": 1, "faces": 1, "first": 1, "after": 0}
    assert lp.counts["sub"]["faces_first"] == lp.counts["sub"]["faces_after"] == 0
    assert any(s.startswith("1 subtractive face-draw(s) on 1 face(s)") for s in lp.disclosures)


def test_an_off_modal_sub_face_draw_is_drawn_in_the_faces_class_and_counted():
    check_sub_off_modal(L)


# ---------------------------------------------------------------------------------------------- item 10
def _box_rows(data, x0, y0, w, h, stride=64):
    """The halfwords of a ``w`` x ``h`` rect of a page loaded ``stride`` halfwords wide from (512, 0)."""
    return b"".join(data[2 * ((y0 + y) * stride + x0):2 * ((y0 + y) * stride + x0 + w)] for y in range(h))


def _frozen_world():
    """G0 on page A, face k at uv (16k, 0)-(16k+15, 15) -- face 0's texels are halfwords (512-515, 0-15) -- on rows
    1-6. VRAM: row 2 rewrites face 0's box with the SAME bytes; row 3 writes outside every box; row 4 a DR_MOVE copies
    the source strip over face 0's box."""
    w = World([_ring()])
    for row in range(1, 7):
        w.draw(row, 0, _tex())
    page_a = BASE_OPS[0][3]
    ops = BASE_OPS + ((2, "load", (512, 0, 4, 16, 0, 0), _box_rows(page_a, 0, 0, 4, 16)),
                      (3, "load", (560, 40, 4, 4, 0, 0), _rand_words(9, 16)),
                      (4, "dr_move", (700, 100, 4, 16, 512, 0), None))
    return w, w.cap(ops=ops)


def check_frozen(M):
    w, cap = _frozen_world()
    pl, _trs, lp = _plan(cap, mod=M)
    (b,) = lp.bindings
    assert (b.tpage, b.clut, b.depth, b.row, b.frame, b.span) == (TPA & 0x19F, CLA, 4, 1, 2, (2, 7))
    assert b.face_draws == 36 and b.frozen == 3, \
        "face 0 on rows 4-6 reads moved texels; the restore and the write outside every box freeze nothing"
    assert (b.changes, b.versions) == (1, 2)
    blk = lp.block()["images"][b.name]
    assert (blk["changes"], blk["versions"], blk["frozen"], blk["face_draws"], blk["frame"]) == (1, 2, 3, 36, 2)
    assert any(s.startswith("animated texels are shown frozen at each page's frame: 3 of 36") for s in lp.disclosures)


def test_frozen_counts():
    check_frozen(L)


def check_reference_frame(M):
    """THE REFERENCE-FRAME LAW and THE MEMORIA CODEC: the page is the replay's at the binding's FIRST exact
    face-draw's row, decoded as Memoria decodes it (this file's own reference, ``_ref``)."""
    w, cap = _frozen_world()
    _pl, _trs, lp = _plan(cap, mod=M)
    (b,) = lp.bindings
    img = lp.images[b.name]
    assert img == _ref(_vram_at(cap, 1), TPA, CLA)
    assert img != _ref(_vram_at(cap, 6), TPA, CLA), "CONTROL: the last row's page differs (face 0's box moved)"
    assert b.name == "ff9_prop_page_%04x_%04x" % (TPA & 0x19F, CLA)


def test_the_page_is_decoded_once_at_its_first_exact_face_draw():
    check_reference_frame(L)


def _world_untextured():
    """A ring every face of which is drawn UNTEXTURED (F4, its stored colour): a look cast whose only look material
    is ``none`` -- no page, no image."""
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x28, pts, rgb=(_col(0, k),)))
    return w


def check_view_transform(M):
    """THE GAMMA CAST: Raw where the look writes a look material -- a textured (``vram``) face, or an untextured
    (``none``) one alone -- Standard on an all-15bpp cast."""
    _pl, _trs, lp = _plan(_world_15().cap(), effect=999, mod=M)
    assert lp.look_materials == 3 and lp.view_transform == "Raw"
    _pl, _trs, un = _plan(_world_untextured().cap(), effect=999, mod=M)
    f = un.counts["faces"]
    assert (f["vram"], f["none"], un.look_materials, un.view_transform) == (0, 6, 6, "Raw") and not un.images, \
        "an untextured-only look cast is Raw: its colours are gamma-space too"
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), tpage=TP15, clut=CLA))
    _pl, _trs, grey = _plan(w.cap(), effect=999, mod=M)
    assert grey.look_materials == 0 and grey.view_transform == "Standard", \
        "THE GAMMA CAST: an all-15bpp look cast imports as R5b's did"


def test_the_gamma_casts_view_transform():
    check_view_transform(L)


def test_the_block_holds_every_section():
    _pl, _trs, lp = _plan(_frozen_world()[1])
    blk = lp.block()
    assert set(blk) == {"version", "settings", "images", "faces", "routes", "face_draws", "sub", "lacking", "guards",
                        "fade", "fold"}, "THE FADE LAW (R5c S8) and THE FOLD WEIGHT LAW (S9) are on by default"
    assert blk["fold"] == dict.fromkeys(L.FOLD_COUNTS, 0), "no culled quad to fold: the five counts, each 0"
    assert L.FOLD_COUNTS == MAN._FOLD_COUNTS, "the validator's copy is look's"
    assert set(blk["guards"]) >= {"raw", "stp_clear", "untextured_before_e1", "mesh_overflow", "misfit_draws",
                                  "decode_error"}
    assert set(blk["faces"]) >= {"vram", "none", "unbound", "inexact_only", "15bpp"}
    assert set(blk["face_draws"]) >= {"exact", "inexact", "15bpp", "off_modal", "classes", "arity_mismatch", "knee"}
    assert blk["face_draws"]["classes"] == {"OPA": 36, "ADD63": 0, "ADD127": 0, "ADD31": 0, "SUB": 0}, \
        "every drawn class named, zeros included"
    assert list(blk["face_draws"]["classes"]) == list(L.CLASS_NAMES) == list(MAN._CLASSES)
    assert MAN._COLOR_DATA == L.COLOR_DATA and MAN._THRESHOLDS == L.THRESHOLD, "the validator's copies are look's"
    assert json.loads(json.dumps(blk)) == blk, "plain JSON"
    assert "fade" not in L.plan(*_plan_args(_frozen_world()[1]), effect=211, fade=False).block(), \
        "a plan made without the fade writes none"
    lp0 = L.plan(*_plan_args(_frozen_world()[1]), effect=211, fold=False)
    assert "fold" not in lp0.block() and lp0.folds is None and "fold" not in lp0.counts, \
        "a plan made without the fold writes none"


# ============================================================================ R5c S4: THE GLB (the writer)
@pytest.fixture
def no_install(monkeypatch, tmp_path):
    """NEVER THE REAL INSTALL, NEVER THE REAL PER-USER FOLDER: a game path resolves from nothing and summon-view's
    per-user folder is under ``tmp_path`` (``export_cast`` guards its output through them)."""
    from ff9mapkit import config, provision
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    monkeypatch.setattr(provision, "_user_dir", lambda sub: tmp_path / "user" / sub)


def _band(count=6, *, r0=600, r1=1200, no_cull=True, extra=0):
    """A closed band of ``count`` FT4 quads SHARING their edges -- vertex 2k inner and 2k + 1 outer at angle k, quad k
    on vertices 2k .. 2k + 3 (mod): every vertex in two faces -- plus ``extra`` vertices no face uses."""
    verts = []
    for k in range(count):
        a = 2 * math.pi * k / count
        verts += [(round(r0 * math.cos(a)), round(r0 * math.sin(a)), 0),
                  (round(r1 * math.cos(a)), round(r1 * math.sin(a)), 50)]
    n = 2 * count
    faces = [("FT4", (2 * k, 2 * k + 1, (2 * k + 2) % n, (2 * k + 3) % n), no_cull) for k in range(count)]
    return verts + [(40 * i, -40 * i, 900) for i in range(extra)], faces


def _band_world(*, never=(), rows=range(1, 5), extra=0, dress=None):
    """The band drawn on ``rows``, every face textured on page A at its own uv (``_uv(k)``: a vertex two faces share
    carries two uv -- THE FIRST-KEY LAW's copy), its stored colour; faces in ``never`` never drawn (grey)."""
    w = World([_band(extra=extra)])
    for row in rows:
        w.draw(row, 0, lambda k, pts, r: None if k in never else (dress or _tex())(k, pts, r))
    return w


def _look_doc(cap, *, effect=211, creature=None, look=True, mod=L, PM=P):
    """``cap`` placed, planned and written through ``glb.cast_document`` (``PM``: the props module whose ``attach``
    writes it -- a mutant's, in the sweep): (placement, tracks, plan, keys, gltf, blob)."""
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    lp = mod.plan(cap, pl, trs, frames, effect=effect) if look else None
    gltf, blob = GLB.cast_document(keys, effect=effect, creature=creature, props=functools.partial(
        PM.attach, pl=pl, trs=trs, key_frames=frames, **({"look": lp.look()} if lp is not None else {})))
    return pl, trs, lp, keys, gltf, blob


def _dec(g, blob, acc):
    return _gltf_io.decode_accessor(g, blob, acc)


def _mesh_of(g, name):
    """The mesh a track node (by its unstamped name) wears."""
    node = next(n for n in g["nodes"] if n.get("name", "").replace(G.VIEW_NAME_MARK, "") == name)
    return g["meshes"][node["mesh"]]


def _corner_writes(g, blob, mesh, fam, keys):
    """Each face's WRITTEN vertex per corner, read off the triangles: the mesh's primitives are its material keys in
    sorted order, each holding its faces' triangles (THE WINDING RULE: ``(c0, c2, c1)``, ``(c1, c2, c3)``; a triangle
    ``(a, c, b)``) in face order. ``keys``: each face's material key."""
    order = sorted(set(keys))
    its = {}
    for k, prim in zip(order, mesh["primitives"]):
        flat = [v[0] for v in _dec(g, blob, prim["indices"])]
        its[k] = iter([tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)])
    out = []
    for fi, cs in enumerate(fam.corners):
        if len(cs) == 3:
            a, c, b = next(its[keys[fi]])
            out.append((a, b, c))
        else:
            t0, t1 = next(its[keys[fi]]), next(its[keys[fi]])
            out.append((t0[0], t0[2], t0[1], t1[2]))
    return out


# ---- CI item 8: THE FIRST-KEY LAW
def _r5b_casts():
    """R5b's synthetic casts, one per shape a vertex key could touch: both cull classes (``mixed``), MIRRORED and
    FLATTENED draws (``poses``), an exploded family with morph targets on both primitives (``exploded``), THE TWIN
    LAW's copies with a target (``twin_targets``), a two-bone skin (``two_bone``) and a textured band whose vertices
    two faces share (``band``)."""
    return {"mixed": TX._mixed_world()[1], "poses": TX._poses_world()[1], "exploded": _exploded_cast(),
            "twin_targets": _twin_targets()[1], "two_bone": _two_bone_cast(), "band": _band_world().cap()}


def _two_bone_cast():
    bw, _verts, block, bones = TX._two_bone_world()
    return bw.cast({2: [{"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(4, 0)]},
                        {"packets": bw.packets(0, row=2, block=block, bones=bones)}]})


def _twin_targets():
    """THE TWIN LAW's shape (``TX._twin_world``) with a morph target: row 1 draws the pool, row 2 a moved record."""
    tw, _c = TX._twin_world()
    base = tw.bases[0]
    pool = PS.container_positions(tw.blob, base)
    moved = [(x + 150, round(y * 1.25), z - 40) for x, y, z in pool]
    recs = [tw.records[0], PS.record(tw.blob, base, enc=PS.enc_of(tw.blob, base), positions=moved)]
    cams = PS.cams(4)
    return moved, PS.arena_cast(tw.blob, recs, {row: [
        {"gap": PS.SEPARATOR}, {"matrix": TX.M(), "slots": [(4, rec)]},
        {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], pos, tw.faces(0))}]
        for row, (rec, pos) in {1: (0, pool), 2: (1, moved)}.items()})


def _glb_sha(cap, path, *, attach=None) -> str:
    """The cast ``.glb`` of ``cap`` with the DEFAULT look (``attach``: an ``attach`` to write it with), written to
    ``path`` -> its sha256."""
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(
        attach or P.attach, pl=pl, trs=trs, key_frames=frames))
    GLB.write(gltf, blob, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


#: R5b's bytes: :func:`_r5b_casts` written by the BASE commit's kit (R5c S3, 4b177344 -- before THE FIRST-KEY LAW and
#: the seam's widening), each ``.glb``'s sha256. The default ``props.Look`` must write them byte for byte.
R5B_PINS = {
    "mixed": "0070dae47be9e72b0821e094158029af5193d927fa4476718a3ab3a1294d6144",
    "poses": "e7e8aa1535727657fece6449751c890cf556ac96417f7a7371e3ab98278112f6",
    "exploded": "66f794c34afe6692a9bfcd1a85885f5a77624c0b477c675eb8c9056dee3b62af",
    "twin_targets": "2cf39dcd849ad8b2159034ce3774336c7c724e04b05390692793e71f8f79e493",
    "two_bone": "793cbec47b74a11145c79de428cf3dfdcfcd985133c7bb86eec7c601c95f111e",
    "band": "0ce176784ba69658ce2809cac03062c7760a49a23d1c2098d17726d34df18329",
}


def check_r5b_bytes(tmp_path, attach=None):
    got = {name: _glb_sha(cap, tmp_path / (name + ".glb"), attach=attach) for name, cap in _r5b_casts().items()}
    assert got == R5B_PINS


def test_the_default_look_writes_r5bs_bytes(tmp_path):
    check_r5b_bytes(tmp_path)


class _ByFace(P.Look):
    """Every corner keyed by its face: a vertex two faces share is written twice."""

    def corner_key(self, fam, face_i, corner):
        return (face_i,)


def check_first_key(PM):
    """THE FIRST-KEY LAW on the band (``PM``: the props module whose ``attach`` writes): the first ``n_vert`` written
    positions ARE the pool, in order; a vertex keys IN PLACE for the first corner using it and copies for each later
    key; the copies sit at their vertices' rest positions."""
    cap = _band_world().cap()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    (t,) = P.tracks(pl, frames)
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(
        PM.attach, pl=pl, trs=[t], key_frames=frames, look=_ByFace()))
    fam = pl.families[t.family]
    mesh = _mesh_of(gltf, t.name)
    pos = _dec(gltf, blob, mesh["primitives"][0]["attributes"]["POSITION"])
    base = [F.view_point(v) for v in pl.bases[t.family]]
    uses = sum(len(cs) for cs in fam.corners)
    assert fam.n_vert == 12 and uses == 24
    assert len(pos) == fam.n_vert + uses - fam.n_vert, "each vertex in two faces: one copy each"
    assert TX._close(pos[:fam.n_vert], base, 1e-6), "the pool first, in order"
    cw = _corner_writes(gltf, blob, mesh, fam, ["nocull"] * len(fam.corners))
    first = {}
    for fi, (cs, ws) in enumerate(zip(fam.corners, cw)):
        for v, wv in zip(cs, ws):
            assert TX._close([pos[wv]], [base[v]], 1e-6)
            if v not in first:
                first[v] = fi
                assert wv == v, "the first corner using a vertex keys it in place"
            else:
                assert wv >= fam.n_vert, "a later key: a copy"


def test_the_first_key_law_keys_a_vertex_in_place_and_copies_it_for_another_key(tmp_path):
    check_first_key(P)


def test_a_first_key_copy_moves_with_its_vertex_in_every_target():
    """A plain family with a morph target (THE TWIN LAW's shape, a moved record): every written vertex -- the pool,
    THE FIRST-KEY LAW's copies, THE TWIN LAW's copies -- lands on its family vertex's drawn position (base + delta)."""
    moved, cap = _twin_targets()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    (t,) = P.tracks(pl, frames)
    fam = pl.families[t.family]
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(
        P.attach, pl=pl, trs=[t], key_frames=frames, look=_ByFace()))
    (prim,) = _mesh_of(gltf, t.name)["primitives"]
    pos, (target,) = _dec(gltf, blob, prim["attributes"]["POSITION"]), prim["targets"]
    delta = _dec(gltf, blob, target["POSITION"])
    of = TX._written_vertex_of(TX._tris(TX.Doc(gltf, blob), prim), fam)
    assert sum(1 for wi in of if wi >= fam.n_vert) == 4 * 4 + 2 * 3 + 3, \
        "every repeat keyed apart (its face): a FIRST-KEY copy where THE TWIN LAW's stood"
    assert len(pos) == len(of) == len(delta)
    for wi, fv in of.items():
        assert TX._close([[pos[wi][i] + delta[wi][i] for i in range(3)]], [F.view_point(moved[fv])], 1e-5)


def _exploded_cast():
    w, recs, snaps = TX._mixed_exploded_world()
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(5)
    named, shows = {1: 1, 2: 2, 3: 3, 4: 3}, {1: 0, 2: 0, 3: 1, 4: 2}
    return PS.arena_cast(w.blob, recs, {row: [
        {"gap": PS.SEPARATOR}, {"matrix": TX.M(), "slots": [(4, named[row])]},
        {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}] for row in named}, n=5)


def test_an_exploded_family_keeps_its_corner_total():
    """An EXPLODED family's corners are its vertices one for one: keyed per face, every corner keys its own slot in
    place -- no copy, the vertex count the corner total -- and the targets are untouched."""
    cap = _exploded_cast()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    (t,) = P.tracks(pl, frames)
    fam = pl.families[t.family]
    assert fam.exploded and fam.n_vert == sum(len(cs) for cs in fam.corners)
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(
        P.attach, pl=pl, trs=[t], key_frames=frames, look=_ByFace()))
    prims = _mesh_of(gltf, t.name)["primitives"]
    assert len(prims) == 2
    for p in prims:
        assert len(_dec(gltf, blob, p["attributes"]["POSITION"])) == fam.n_vert and len(p["targets"]) == 2


class _Rec(P.Look):
    """Keys every corner by its family vertex mod 3 (a twin face shares its original's keys, so THE TWIN LAW copies
    it) and writes TEXCOORD_0 = (key / 4, 0.5): what each written vertex was keyed with, read back."""

    def corner_key(self, fam, face_i, corner):
        return (fam.corners[face_i][corner] % 3,)

    def attributes(self, keys):
        self.keys = list(keys)
        return {"TEXCOORD_0": ([c for k in keys for c in ((k[0] / 4.0 if k else -1.0), 0.5)], _gltf_io.FLOAT, "VEC2")}


def test_twin_copies_keep_their_slots_key():
    _w, cap = TX._twin_world()
    look = _Rec()
    pl, (t,), _k, gltf, blob = TX._document(cap, look=look)
    fam = pl.families[t.family]
    (prim,) = _mesh_of(gltf, t.name)["primitives"]
    of = TX._written_vertex_of(TX._tris(TX.Doc(gltf, blob), prim), fam)
    twins = [wi for wi in of if wi >= fam.n_vert]
    assert len(twins) == 4 * 4 + 2 * 3 + 3, "THE TWIN LAW's copies (no FIRST-KEY copy: the keys follow the vertex)"
    assert all(look.keys[wi] == (of[wi] % 3,) for wi in of), "every copy wears its slot's key, the suffix stripped"
    uv = _dec(gltf, blob, prim["attributes"]["TEXCOORD_0"])
    assert all(uv[wi][0] == (of[wi] % 3) / 4.0 for wi in of)


def test_a_look_attribute_that_does_not_fit_is_a_look_refusal():
    class Short(P.Look):
        def attributes(self, keys):
            return {"COLOR_0": ([1.0] * (4 * len(keys) - 4), _gltf_io.FLOAT, "VEC4")}

    class Clash(P.Look):
        def attributes(self, keys):
            return {"POSITION": ([0.0] * (3 * len(keys)), _gltf_io.FLOAT, "VEC3")}
    _w, cap = TX._mixed_world()
    for bad, why in ((Short(), "holds"), (Clash(), "overwrite")):
        with pytest.raises(P.LookRefusal, match=why):
            TX._document(cap, look=bad)


def test_the_two_bone_familys_copies_keep_their_joints():
    """A MULTI-bone family: each FIRST-KEY copy is skinned to its vertex's bone (JOINTS_0), weight 1."""
    pl, (t,), _k, gltf, blob = TX._document(_two_bone_cast(), look=_ByFace())
    fam = pl.families[t.family]
    (prim,) = _mesh_of(gltf, t.name)["primitives"]
    of = TX._written_vertex_of(TX._tris(TX.Doc(gltf, blob), prim), fam)
    jts = _dec(gltf, blob, prim["attributes"]["JOINTS_0"])
    wts = _dec(gltf, blob, prim["attributes"]["WEIGHTS_0"])
    assert len(jts) == len(wts) == len(_dec(gltf, blob, prim["attributes"]["POSITION"]))
    assert all(jts[wi][0] == fam.bone_of[fv] and wts[wi] == (1.0, 0.0, 0.0, 0.0) for wi, fv in of.items())


# ---- CI item 9: the glb read back
def _texels(g, blob, im):
    from PIL import Image
    bv = g["bufferViews"][im["bufferView"]]
    data = bytes(blob[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]])
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return Image.open(io.BytesIO(data)).convert("RGBA").tobytes()


def _two_page_band():
    """The band on pages A (faces 0-3, OPA) and B (faces 4-5, ADD127 semi: abr 1)."""
    def dress(k, pts, r):
        if k < 4:
            return _tex()(k, pts, r)
        return _pk(0x2E, pts, uv=_uv(k), clut=CLB, tpage=_tpage(9, 0, 0, abr=1), rgb=(_col(0, k),))
    return _band_world(dress=dress)


def check_glb(M, tmp_path=None, *, creature=False):
    """CI item 9 on a two-page band: the page images, the sampler, the textures, the materials, TEXCOORD_0 and
    COLOR_0 per corner, read back."""
    w = _two_page_band()
    mdl = None
    if creature:
        from tests import test_summon_view_creature as TCR
        w.creature(*range(1, 5))
        mdl, _owner = TCR.model()
    cap = w.cap(nb=3 if creature else 0)
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    lp = M.plan(cap, pl, trs, frames, effect=211)
    part = (lambda: CR.attach(mdl, CR.bake(cap, frames, mdl))) if creature else (lambda: None)
    bare, _bb = GLB.cast_document(keys, effect=211, creature=part())
    g, blob = GLB.cast_document(keys, effect=211, creature=part(), props=functools.partial(
        P.attach, pl=pl, trs=trs, key_frames=frames, look=lp.look()))
    (t,) = trs
    fam = pl.families[t.family]
    fls = lp.faces[t.family]
    # ---- images: one PNG bufferView per binding, after the creature's, with complete extras
    n_img = len(bare.get("images") or ())
    assert (bare.get("images") or []) == g.get("images", [])[:n_img], "the creature's images hold"
    assert (bare.get("textures") or []) == g.get("textures", [])[:len(bare.get("textures") or ())]
    assert (bare.get("samplers") or []) == g.get("samplers", [])[:len(bare.get("samplers") or ())]
    assert (bare.get("materials") or []) == g.get("materials", [])[:len(bare.get("materials") or ())]
    assert g["nodes"][:len(bare["nodes"])] == bare["nodes"] and g["meshes"][:len(bare.get("meshes", []))] == \
        bare.get("meshes", [])
    props_imgs = g["images"][n_img:]
    assert [im["name"] for im in props_imgs] == [M.IMAGE_NAME % (TPA & 0x19F, CLA), M.IMAGE_NAME % (TPB & 0x19F, CLB)]
    for im, b in zip(props_imgs, lp.bindings):
        assert im["mimeType"] == "image/png" and "uri" not in im
        assert im["extras"] == {"ff9_tpage": "%#x" % b.tpage, "ff9_clut": "%#06x" % b.clut, "ff9_depth": 4,
                                "ff9_frame": b.frame}
        assert _texels(g, blob, im) == lp.images[im["name"]], "the PNG holds the decoded page, row 0 VRAM line TY"
    # ---- the sampler: appended at len(samplers); the textures name it
    si = len(bare.get("samplers") or ())
    assert g["samplers"][si:] == [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}]
    texs = g["textures"][len(bare.get("textures") or ()):]
    assert texs == [{"source": n_img + i, "sampler": si} for i in range(2)]
    # ---- materials: per key, doubleSided the no-cull flag, THE CUTOUT, the extras complete
    mesh = _mesh_of(g, t.name)
    mkeys = [fl.material_key(bool(f.get("no_cull"))) for fl, f in zip(fls, fam.faces)]
    mats = {g["materials"][p["material"]]["name"]: g["materials"][p["material"]] for p in mesh["primitives"]}
    assert sorted(mats) == sorted({"ff9_prop_" + k.replace("|", "_") for k in mkeys})
    for k in set(mkeys):
        m = mats["ff9_prop_" + k.replace("|", "_")]
        ex = m["extras"]
        assert list(ex)[:len(M.MATERIAL_EXTRAS)] == list(M.MATERIAL_EXTRAS) and ex["ff9_look"] == 1
        assert ex["ff9_colour_space"] == "gamma" and m["doubleSided"] is k.startswith("nocull|")
        assert m["pbrMetallicRoughness"]["metallicFactor"] == 0.0 and m["pbrMetallicRoughness"]["roughnessFactor"] == 1.0
        kind = k.split("|")[1]
        assert ex["ff9_texture"] == kind
        if kind == "vram":
            tex = m["pbrMetallicRoughness"]["baseColorTexture"]
            img = g["images"][g["textures"][tex["index"]]["source"]]
            assert tex["texCoord"] == 0 and k.split("|")[4:6] == [img["extras"]["ff9_tpage"][2:].zfill(4),
                                                                  img["extras"]["ff9_clut"][2:]]
            assert ex["ff9_textured"] is True and ex["ff9_raw"] is False and ex["ff9_sub"] is None
            if ex["ff9_blend"] == "OPA":
                assert (m["alphaMode"], m["alphaCutoff"], ex["ff9_alpha"]) == ("MASK", 0.5, 128)
                assert ex["ff9_alpha_cut"] == 0.0295 and ex["ff9_vscale"] == pytest.approx(2.0)
            else:
                assert (m["alphaMode"], ex["ff9_blend"], ex["ff9_alpha"]) == ("BLEND", "ADD", 127)
                assert ex["ff9_alpha_cut"] is None and ex["ff9_vscale"] == pytest.approx(2.0 * 254 / 255)
        else:
            assert kind == "unbound" and ex["ff9_placeholder"] is True and "baseColorTexture" not in \
                m["pbrMetallicRoughness"] and m["pbrMetallicRoughness"]["baseColorFactor"] == list(P.GREY)
    # ---- TEXCOORD_0 and COLOR_0 per corner, on the copy each corner uses; one shared vertex buffer
    attrs = [p["attributes"] for p in mesh["primitives"]]
    assert all(a == attrs[0] for a in attrs) and set(attrs[0]) == {"POSITION", "TEXCOORD_0", "COLOR_0"}
    for a in ("TEXCOORD_0", "COLOR_0"):
        acc = g["accessors"][attrs[0][a]]
        assert acc["componentType"] == _gltf_io.FLOAT and acc["type"] == ("VEC2" if a == "TEXCOORD_0" else "VEC4")
    uv = _dec(g, blob, attrs[0]["TEXCOORD_0"])
    col = _dec(g, blob, attrs[0]["COLOR_0"])
    cw = _corner_writes(g, blob, mesh, fam, mkeys)
    for fi, (fl, ws) in enumerate(zip(fls, cw)):
        for j, wv in enumerate(ws):
            if fl.grey:
                assert uv[wv] == (0.0, 0.0) and col[wv] == (1.0, 1.0, 1.0, 1.0), "grey: white at uv 0"
                continue
            u, v = fl.uv[j]
            assert uv[wv] == ((u + 0.5) / 256, (v + 0.5) / 256)
            assert col[wv] == pytest.approx(tuple(c / 255 for c in lp.stored[t.family][fi][j]) + (1.0,), abs=1e-7)
            assert col[wv][3] == 1.0
    # ---- still one animation; the view-only stamp holds
    assert len(g["animations"]) == 1 and F.is_view_only(g)
    assert all(G.VIEW_NAME_MARK in m["name"] for m in g["meshes"])
    return lp, g


def test_the_glb_read_back_on_a_camera_only_cast():
    _lp, g = check_glb(L)
    assert g["samplers"] == [L.SAMPLER], "no creature: the prop sampler is sampler 0"


def test_the_glb_read_back_beside_the_creature():
    lp, g = check_glb(L, creature=True)
    assert len(g["samplers"]) == 2 and g["samplers"][0] != L.SAMPLER, "the creature's NEAREST / REPEAT holds index 0"


def check_grey_white(M):
    """Never-drawn faces (grey, ``()``) and a vertex no face uses: white at uv 0; a vertex a grey face and a bound
    face share is copied (two keys)."""
    w = _band_world(never=(2,), extra=1)
    pl, (t,), lp, _keys, g, blob = _look_doc(w.cap(), mod=M)
    fam = pl.families[t.family]
    fls = lp.faces[t.family]
    assert fls[2].kind == "unbound" and fam.n_vert == 13
    mesh = _mesh_of(g, t.name)
    attrs = mesh["primitives"][0]["attributes"]
    uv, col = _dec(g, blob, attrs["TEXCOORD_0"]), _dec(g, blob, attrs["COLOR_0"])
    assert uv[12] == (0.0, 0.0) and col[12] == (1.0, 1.0, 1.0, 1.0), "the unused vertex: white at uv 0"
    mkeys = [fl.material_key(True) for fl in fls]
    cw = _corner_writes(g, blob, mesh, fam, mkeys)
    for ws in cw[2]:
        assert uv[ws] == (0.0, 0.0) and col[ws] == (1.0, 1.0, 1.0, 1.0), "the grey face: white at uv 0"
    assert len(uv) == 13 + 12, "every vertex in two faces of distinct keys: one copy each (the unused one none)"


def test_grey_and_unused_vertices_are_white_at_uv_0():
    check_grey_white(L)


def check_glb_colours(M):
    """COLOR_0 is the STORED colour (THE ARITY RULE), whatever colour the packets were drawn at."""
    w = _world_arity()
    cap = w.cap()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    lp = M.plan(cap, pl, trs, frames, effect=211)
    g, blob = GLB.cast_document(keys, effect=211, props=functools.partial(P.attach, pl=pl, trs=trs,
                                                                          key_frames=frames, look=lp.look()))
    for t in trs:
        fam = pl.families[t.family]
        mesh = _mesh_of(g, t.name)
        fls = lp.faces[t.family]
        col = _dec(g, blob, mesh["primitives"][0]["attributes"]["COLOR_0"])
        mkeys = [fl.material_key(bool(f.get("no_cull"))) for fl, f in zip(fls, fam.faces)]
        for fi, ws in enumerate(_corner_writes(g, blob, mesh, fam, mkeys)):
            want = [c for rgb in L.stored_colours(cap.container, fam)[fi] for c in (*(x / 255 for x in rgb), 1.0)]
            assert [c for wv in ws for c in col[wv]] == pytest.approx(want, abs=1e-7)


def test_color_0_is_the_stored_colour_never_the_packets():
    check_glb_colours(L)


def check_mirrored_keys(M):
    """A MIRRORED track's mesh takes the same keys: its attributes equal the plain mesh's, vertex for vertex."""
    w = World([_band()])
    mir = (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    for row, r9 in ((1, IDENT), (2, mir), (3, IDENT)):
        pos = [v[:3] for v in P.record_positions(w.w.records[0])]
        bodies = PS.draw_packets(CAMS[row], [(r9, (0, 0, 0))], pos, w.w.faces(0))
        out = [_tex()(k, _corners(b), row) for k, b in enumerate(bodies)]
        w.layout[row] += [{"gap": PS.SEPARATOR}, {"matrix": TX.M((0, 0, 0), r9), "slots": [(1, 0)]},
                          {"packets": out}]
    pl, trs, lp, _keys, g, blob = _look_doc(w.cap(), mod=M)
    assert [t.mirrored for t in trs] == [False, True]
    a, b = (_mesh_of(g, t.name)["primitives"][0]["attributes"] for t in trs)
    for name in ("POSITION", "TEXCOORD_0", "COLOR_0"):
        assert _dec(g, blob, a[name]) == _dec(g, blob, b[name])


def test_a_mirrored_mesh_takes_the_same_keys():
    check_mirrored_keys(L)


def test_every_kind_writes_its_material_and_its_extras():
    """Face 0 untextured opaque (F4: ``none``, OPAQUE), face 1 untextured semi before any DR_TPAGE (``none``, ADD63,
    BLEND), face 2 on a 15bpp page (grey ``15bpp``, its route), face 3 never drawn (grey ``unbound``), faces 4-5 on page
    A: every look material's extras complete, the grey ones R5b's grey body; the ``none`` corners their stored colour
    at uv 0, the grey ones white at uv 0."""
    def dress(k, pts, r):
        if k == 0:
            return _pk(0x28, pts, rgb=(_col(0, k),))
        if k == 1:
            return _pk(0x2A, pts, rgb=(_col(0, k),))
        if k == 2:
            return _pk(0x2C, pts, uv=_uv(k), clut=CLA, tpage=TP15, rgb=(_col(0, k),))
        return None if k == 3 else _tex()(k, pts, r)
    pl, (t,), lp, _keys, g, blob = _look_doc(_band_world(dress=dress).cap())
    fam = pl.families[t.family]
    fls = lp.faces[t.family]
    assert [f.kind for f in fls] == ["none", "none", "15bpp", "unbound", "vram", "vram"]
    assert [f.cls for f in fls[:2]] == ["OPA", "ADD63"] and lp.counts["guards"]["untextured_before_e1"] == 4
    mesh = _mesh_of(g, t.name)
    mkeys = [fl.material_key(True) for fl in fls]
    mats = [g["materials"][mesh["primitives"][sorted(set(mkeys)).index(k)]["material"]] for k in mkeys]
    for m, fl in zip(mats, fls):
        ex = m["extras"]
        assert tuple(ex)[:len(L.MATERIAL_EXTRAS)] == L.MATERIAL_EXTRAS and ex["ff9_texture"] == fl.kind
        assert m["doubleSided"] is True and ex["ff9_look"] == 1 and ex["ff9_colour_space"] == "gamma"
    none_opa, none_add, g15, unb = mats[:4]
    assert none_opa["alphaMode"] == "OPAQUE" and "baseColorTexture" not in none_opa["pbrMetallicRoughness"]
    assert none_opa["pbrMetallicRoughness"]["baseColorFactor"] == [1.0, 1.0, 1.0, 1.0]
    assert (none_opa["extras"]["ff9_textured"], none_opa["extras"]["ff9_alpha"], none_opa["extras"]["ff9_alpha_cut"]) \
        == (False, 128, None) and none_opa["extras"]["ff9_vscale"] == pytest.approx(2.0 * 128 / 255)
    assert none_add["alphaMode"] == "BLEND" and none_add["extras"]["ff9_blend"] == "ADD"
    assert none_add["extras"]["ff9_vscale"] == pytest.approx(2.0 * 63 / 255), "untextured: the alpha not doubled"
    for grey in (g15, unb):
        assert grey["pbrMetallicRoughness"]["baseColorFactor"] == list(P.GREY) and grey["extras"]["ff9_placeholder"]
        assert "alphaMode" not in grey and "baseColorTexture" not in grey["pbrMetallicRoughness"]
    assert g15["extras"]["ff9_route"] == fls[2].route and fls[2].route in g15["name"]
    assert g15["extras"]["ff9_textured"] is True and g15["extras"]["ff9_blend"] == "OPA"
    assert all(unb["extras"][k] is None for k in L.MATERIAL_EXTRAS[2:-1]), "unbound: no class, no route"
    attrs = mesh["primitives"][0]["attributes"]
    uv, col = _dec(g, blob, attrs["TEXCOORD_0"]), _dec(g, blob, attrs["COLOR_0"])
    for fi, ws in enumerate(_corner_writes(g, blob, mesh, fam, mkeys)[:4]):
        for j, wv in enumerate(ws):
            want = (1.0, 1.0, 1.0, 1.0) if fls[fi].grey else (*(c / 255 for c in lp.stored[t.family][fi][j]), 1.0)
            assert uv[wv] == (0.0, 0.0) and col[wv] == pytest.approx(want, abs=1e-7)
    assert lp.view_transform == "Raw"


def test_double_sided_follows_each_faces_cull_class():
    """Culled faces (single-sided) and no-cull faces (double-sided), whatever they wear."""
    _w, cap = TX._mixed_world()
    pl, (t,), lp, _keys, g, _blob = _look_doc(cap, effect=999)
    fam = pl.families[t.family]
    mesh = _mesh_of(g, t.name)
    mkeys = [fl.material_key(bool(f.get("no_cull"))) for fl, f in zip(lp.faces[t.family], fam.faces)]
    order = sorted(set(mkeys))
    for k, f in zip(mkeys, fam.faces):
        m = g["materials"][mesh["primitives"][order.index(k)]["material"]]
        assert m["doubleSided"] is bool(f.get("no_cull"))
    assert {k.split("|")[0] for k in mkeys} == {"cull", "nocull"}


# ---- CI item 12: --no-look, the look line, the look's refusals
def _cli_capture(tmp_path):
    """The textured band as a capture on disk (the CLI reads a file): its VRAM log's table counts set to the log
    :func:`_set_vram` laid in."""
    cap = _two_page_band().cap(effect=211)
    tab = cap.manifest["tables"]
    tab["vram_ops"]["rows"], tab["uploads"]["rows"] = len(cap.vram_ops), len(cap.uploads)
    return CAP.write(cap, tmp_path / "cap" / "ef211_r0_player.ff9cast")


#: the CLI's export of :func:`_cli_capture` by the BASE commit's kit (R5c S3, 4b177344): the ``.glb`` and the
#: ``.view.json`` sha256 -- ``--no-look`` must write them byte for byte
CLI_PINS = {"glb": "97ffcc55d04d5d9472fa35444a5fca2053bbc4ff4620acaa8bc14c67f01e55fb",
            "view": "4f89cf3f62a2260109b474742a6cd3deaedc69e46435c91641d87cfbd1e76a94"}


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_no_look_writes_r5bs_bytes_and_says_so(tmp_path, no_install, capsys):
    path = _cli_capture(tmp_path)
    rc = cli.main(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o"), "--no-look"])
    out = capsys.readouterr().out
    assert rc == 0
    stem = tmp_path / "o" / "ef211_r0_player_cast"
    assert {"glb": _sha(stem.with_suffix(".glb")), "view": _sha(stem.with_name(stem.name + ".view.json"))} == CLI_PINS
    assert "  look: off (--no-look): R5b's grey placeholder props" in out.splitlines()
    # R5c S6: the look is the DEFAULT -- the export without a flag is the look cast, byte for byte the one
    # ``export_cast(look=True)`` writes, never R5b's
    rc = cli.main(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "d")])
    assert rc == 0 and _sha(tmp_path / "d" / "ef211_r0_player_cast.glb") != CLI_PINS["glb"]
    CAST.export_cast(path, out=tmp_path / "t", look=True)
    for name in ("ef211_r0_player_cast.glb", "ef211_r0_player_cast.view.json"):
        assert _sha(tmp_path / "d" / name) == _sha(tmp_path / "t" / name)
    side = json.loads((tmp_path / "d" / "ef211_r0_player_cast.view.json").read_text(encoding="utf-8"))
    assert side["props"]["version"] == 2 and side["view_transform"] == "Raw"
    res = CAST.export_cast(path, out=tmp_path / "n")                   # the API's default too
    assert res["look"] is not None and _sha(res["glb"]) == _sha(tmp_path / "t" / "ef211_r0_player_cast.glb")


def test_the_look_line_prints_what_the_export_wrote(tmp_path, no_install, capsys):
    path = _cli_capture(tmp_path)
    rc = cli.main(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")])
    out = capsys.readouterr().out
    assert rc == 0
    (line,) = [ln for ln in out.splitlines() if ln.startswith("  look: ")]
    side = json.loads((tmp_path / "o" / "ef211_r0_player_cast.view.json").read_text(encoding="utf-8"))
    lk = side["props"]["look"]
    fro = sum(i["frozen"] for i in lk["images"].values())
    tot = sum(i["face_draws"] for i in lk["images"].values())
    fade = lk["fade"]
    shown = sum(nd["draws"] for nd in side["props"]["nodes"].values())
    head, sep, tail = line.partition("; fade: ")
    assert head == ("  look: 2 page image(s), 2 look material(s); %d of %d textured face-draw(s) drew other texels "
                    "than the page's frame (%.1f%%, shown frozen); grey faces: none; view transform Raw"
                    % (fro, tot, 100.0 * fro / tot)) and sep
    keys, nodes, faded, of = (int(x) for x in re.fullmatch(
        r"(\d+) key\(s\) on (\d+) node\(s\), (\d+) of (\d+) shown node-key\(s\) faded", tail).groups())
    assert (keys, nodes, of) == (sum(len(r) for r in fade.values()), len(fade), shown) and 0 <= faded <= shown
    assert side["view_transform"] == "Raw" and MAN.loads(json.dumps(side))
    g, _blob = _gltf_io.read_glb(tmp_path / "o" / "ef211_r0_player_cast.glb")
    assert sum(1 for m in g["materials"] if m["extras"].get("ff9_look") == 1) == 2
    assert cli.build_parser().parse_args(["summon-view", "make", "--no-look"]).no_look is True
    assert cli.build_parser().parse_args(["summon-view", "make"]).no_look is False
    with pytest.raises(SystemExit):                                     # S4's temporary --look is gone (S6)
        cli.build_parser().parse_args(["summon-view", "export", "--look"])


def test_the_look_line_names_the_folds_shape_keys():
    """R5c S9: the look line names THE FOLD's quads and shape keys (``cast.look_summary``'s ``fold``), and the quads it
    refused; nothing where the plan folded nothing."""
    w, _q = _fold_world()
    pl, trs, lp, _keys, g, _blob = _look_doc(w.cap())
    lk = CAST.look_summary(lp, g)
    assert lk["fold"] == {"quads": 1, "targets": 1, "weighted_tracks": 1, "refused": 0}
    assert cli._summon_look_text(lk, None).endswith("; fold: 1 quad(s), 1 shape key(s) on 1 node(s)")
    assert "fold" not in cli._summon_look_text(dict(lk, fold={"quads": 0, "targets": 0, "weighted_tracks": 0,
                                                               "refused": 0}), None)
    assert cli._summon_look_text(dict(lk, fold={"quads": 0, "targets": 0, "weighted_tracks": 0, "refused": 2}),
                                 None).endswith("; fold: 0 quad(s), 0 shape key(s) on 0 node(s), 2 quad(s) refused "
                                                "(THE FOLD SPLIT stands)")


def test_a_look_refusal_names_no_look(tmp_path, no_install, monkeypatch):
    path = _cli_capture(tmp_path)

    def refused(*_a, **_k):
        raise L.LookError("a refused plan")
    with monkeypatch.context() as m:
        m.setattr(L, "plan", refused)
        with pytest.raises(CAST.CastError, match="a refused plan -- export with --no-look"):
            CAST.export_cast(path, out=tmp_path / "a", look=True)
        with pytest.raises(CAST.CastError, match="a refused plan -- export with --no-look"):
            CAST.export_cast(path, out=tmp_path / "a")                  # the default plans the look (S6)
        CAST.export_cast(path, out=tmp_path / "b", look=False)          # --no-look never plans

    def material(self, key):
        raise L.LookError("a refused material")
    with monkeypatch.context() as m:
        m.setattr(L.PropLook, "material", material)
        with pytest.raises(CAST.CastError, match="a refused material -- export with --no-look"):
            CAST.export_cast(path, out=tmp_path / "c", look=True)

    def broken(*_a, **_kw):
        raise ValueError("a broken table")
    monkeypatch.setattr(P, "place", broken)
    with pytest.raises(CAST.CastError, match="a broken table -- export without props"):
        CAST.export_cast(path, out=tmp_path / "d", look=True)


def test_a_cli_look_refusal_exits_1_naming_no_look(tmp_path, no_install, monkeypatch, capsys):
    path = _cli_capture(tmp_path)

    def begin(self, gltf, buf):
        raise L.LookError("no pages")
    monkeypatch.setattr(L.PropLook, "begin", begin)
    rc = cli.main(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")])
    err = capsys.readouterr().err
    assert rc == 1 and "no pages -- export with --no-look for R5b's grey props, or --no-props" in err


# ============================================================================ R5c S5: THE SIDECAR (CI item 11)
def _v2(cap=None, *, effect=211):
    """A look cast's sidecar pieces: (plan, the props block v2, ``MAN.make``'s keywords for the whole document)."""
    pl, trs, lp, keys, g, _blob = _look_doc(cap if cap is not None else _two_page_band().cap(effect=effect),
                                             effect=effect)
    block = P.manifest_block(pl, trs, g, look=lp)
    kw = dict(effect=effect, glb="x_cast.glb", frame_start=keys[0].frame, frame_end=keys[-1].frame,
              camera_node=GLB.CAMERA_NODE, view_transform=lp.view_transform)
    return lp, block, kw


def _doc(block, kw, MM=MAN, **over):
    return MM.make(**dict(kw, props=block, **over))


def test_v1_and_v2_validate_and_round_trip():
    lp, block, kw = _v2()
    stamped = {n.replace(G.VIEW_NAME_MARK, ""): n for n in block["nodes"]}
    assert block["version"] == 2 == P.PROPS_VERSION_LOOK and block["look"] == lp.block(names=stamped)
    assert set(block["look"]["fade"]) == set(block["nodes"]) and all(G.VIEW_NAME_MARK in n for n in block["nodes"]), \
        "THE FADE LAW's runs keyed by the nodes' names as the document (and Blender) holds them"
    assert MAN.PROPS_VERSIONS == (1, 2) and MAN.loads(MAN.dumps(_doc(block, kw)))["props"] == block
    assert kw["view_transform"] == "Raw"
    v1 = TX._block()
    assert v1["version"] == 1 and "look" not in v1
    assert MAN.loads(MAN.dumps(_doc(v1, dict(kw, view_transform="Standard"))))["props"] == json.loads(json.dumps(v1))


def check_v2_counts(MM):
    """Version 2 requires its look and ``draws.with_polys`` / ``written`` / ``off_keys``; version 1 never did."""
    _lp, block, kw = _v2()
    for sec, key in (("draws", "with_polys"), ("draws", "written"), ("draws", "off_keys"), (None, "look")):
        b = json.loads(json.dumps(block))
        del (b[sec] if sec else b)[key]
        with pytest.raises(ValueError, match="props.*missing %r|props: version 2 is missing its look" % key):
            _doc(b, kw, MM)
    v1 = TX._block()
    for k in ("with_polys", "written", "off_keys"):
        v1["draws"].pop(k, None)
    MM.make(effect=999, glb="x.glb", frame_start=1, frame_end=4, camera_node="c", props=v1)


def test_v2_requires_its_look_and_its_counts():
    check_v2_counts(MAN)


def check_versions(MM):
    """A props or look version newer than the reader's says "update the add-on"; another one "re-export the cast"; a
    version-1 block holding a look is refused."""
    _lp, block, kw = _v2()
    for path, v in ((("version",), 3), (("look", "version"), 2)):
        b = json.loads(json.dumps(block))
        (b["look"] if path[0] == "look" else b)[path[-1]] = v
        with pytest.raises(ValueError, match="version %d; this reader knows .* -- update the add-on" % v):
            _doc(b, kw, MM)
    for v in (0, True, "2"):
        with pytest.raises(ValueError, match="re-export the cast"):
            _doc(dict(block, version=v), kw, MM)
    with pytest.raises(ValueError, match="a look block needs props version 2"):
        _doc(dict(block, version=1), kw, MM)


def test_a_newer_version_says_update_the_add_on_and_a_v1_look_is_refused():
    check_versions(MAN)


#: a ``_LOOK_BAD`` value: delete the key
_GONE = object()
#: malformed ``props.look`` fields: (path, value), each refused; ``<img>`` the first image, ``_GONE`` deletes
_LOOK_BAD = [
    (("settings",), _GONE), (("settings", "color"), 0), (("settings", "col_intensity"), 3),
    (("settings", "sub_order"), 3), (("settings", "add_order"), 2), (("settings", "threshold"), 1.5),
    (("settings", "sub_swaps"), [[1004]]), (("images",), []), (("images", "<img>", "tpage"), "9a"),
    (("images", "<img>", "clut"), 7), (("images", "<img>", "depth"), 2), (("images", "<img>", "depth"), True),
    (("images", "<img>", "span"), [5]), (("images", "<img>", "frozen"), 10 ** 9),
    (("images", "<img>", "frame"), 10 ** 6), (("images", "<img>", "versions"), 0),
    (("images", "<img>", "changes"), -1), (("faces", "vram"), -1), (("faces", "15bpp"), _GONE),
    (("faces",), []), (("routes",), {"NOWHERE": 0}), (("routes",), {"GENERATED": 1}), (("routes",), {"": 0}),
    (("face_draws", "off_modal"), {"binding": 0, "uv": 0}),
    (("face_draws", "classes"), dict.fromkeys(("OPA", "ADD63", "ADD127", "ADD31", "SUB", "ADD64"), 1)),
    (("face_draws", "knee"), 1.5), (("face_draws", "exact"), _GONE), (("face_draws", "off_modal_fallback"), [1]),
    (("sub", "off_modal", "first"), 1), (("sub", "minority"), -2), (("lacking", "packets"), "3"),
    (("guards", "decode_error"), _GONE), (("guards", "raw"), None), (("extra",), 1),
    (("fade",), {"n": [[3, 5000]]}), (("fade",), {"n": [[3, 100], [3, 200]]}), (("fade",), {"n": []}),
    (("fade",), {"": [[3, 100]]}), (("fade",), {"n": [[True, 100]]}), (("fade",), []), (("fold",), {"quads": 0}),
    (("fold",), {k: 0 for k in ("quads", "targets", "weighted_tracks", "refused_families")}),
]
#: S5's review: look blocks each section of which is well formed but whose counts contradict another's -> (changes:
#: path -> value, applied in order; ``<img>`` the first image), each refused
_LOOK_INCONSISTENT = {
    "colour_inf": {("settings", "color"): float("inf")},
    "colour_7": {("settings", "color"): 7.0},
    "colour_off_its_intensity": {("settings", "col_intensity"): 0, ("settings", "color"): 2.0},
    "threshold_half": {("settings", "threshold"): 0.5},
    "swaps_decreasing": {("settings", "sub_swaps"): [[1193, 0], [1004, 2]]},
    "class_unnamed": {("face_draws", "classes"): {"OPA": 36}},
    "inexact_over_unbound": {("faces", "unbound"): 0, ("faces", "inexact_only"): 1},
    "decode_error_over_unbound": {("faces", "unbound"): 0, ("guards", "decode_error"): 1},
    "sub_faces_over_draws": {("sub", "off_modal"): {"face_draws": 2, "faces": 3, "first": 2, "after": 0}},
    "sub_faces_without_draws": {("sub", "off_modal"): {"face_draws": 0, "faces": 1, "first": 0, "after": 0}},
    "sub_draws_without_faces": {("sub", "off_modal"): {"face_draws": 2, "faces": 0, "first": 2, "after": 0}},
    "lacking_bindings_over_packets": {("lacking",): {"packets": 2, "bindings": 3}},
    "lacking_packets_unbound": {("lacking",): {"packets": 2, "bindings": 0}},
    "lacking_bindings_unpacketed": {("lacking",): {"packets": 0, "bindings": 1}},
    "route_word_twice": {("routes",): {"GENERATED+GENERATED": 0}},
    "images_without_vram": {("images",): {}},
    "more_images_than_vram": {("faces", "vram"): 1},
    "image_never_drawn": {("images", "<img>", "face_draws"): 0, ("images", "<img>", "frozen"): 0},
}
#: ... and the sound variants beside them, each accepted (the checks refuse no consistent block)
_LOOK_CONSISTENT = {
    "sub_off_modal": {("sub", "off_modal"): {"face_draws": 2, "faces": 2, "first": 1, "after": 1}},
    "lacking": {("lacking",): {"packets": 3, "bindings": 2}},
    "routes": {("faces", "15bpp"): 3, ("faces", "unbound"): 3, ("faces", "inexact_only"): 1,
               ("guards", "decode_error"): 2, ("routes",): {"GENERATED+BACKGROUND": 2, "BLUR": 1}},
    "swaps": {("settings", "sub_swaps"): [[1004, 2], [1193, 0]]},
}


def _with(block, changes):
    b = json.loads(json.dumps(block))
    for path, value in changes.items():
        holder = b["look"]
        for k in path[:-1]:
            holder = holder[next(iter(holder)) if k == "<img>" else k]
        holder[path[-1]] = value
    return b


def check_consistency(MM):
    """Every inconsistent look block refused, every sound variant accepted."""
    _lp, block, kw = _v2()
    s = block["look"]["settings"]
    assert s["color"] == L.COLOR_DATA[s["col_intensity"]] != 1.0, "the base block's colour is its scale, not 1.0"
    assert len(block["look"]["images"]) == 2 and block["look"]["faces"]["vram"] > 1
    for name, changes in _LOOK_INCONSISTENT.items():
        with pytest.raises(ValueError, match="props"):
            _doc(_with(block, changes), kw, MM)
    for name, changes in _LOOK_CONSISTENT.items():
        _doc(_with(block, changes), kw, MM)


@pytest.mark.parametrize("name", sorted(_LOOK_INCONSISTENT))
def test_a_look_block_whose_counts_contradict_each_other_is_refused(name):
    _lp, block, kw = _v2()
    with pytest.raises(ValueError, match="props"):
        _doc(_with(block, _LOOK_INCONSISTENT[name]), kw)


def test_the_consistency_checks_accept_every_sound_block():
    check_consistency(MAN)


def _look_refused(MM, block, kw, path, value) -> bool:
    """``block`` with ``props.look`` at ``path`` set to ``value`` (``_GONE``: deleted) -> whether ``MM`` refuses it."""
    b = json.loads(json.dumps(block))
    holder = b["look"]
    for k in path[:-1]:
        holder = holder[next(iter(holder)) if k == "<img>" else k]
    if value is _GONE:
        del holder[path[-1]]
    else:
        holder[path[-1]] = value
    try:
        _doc(b, kw, MM)
    except ValueError as e:
        return "props" in str(e)
    return False


@pytest.mark.parametrize("path, value", _LOOK_BAD, ids=[".".join(p) + "=" + repr(v)[:20] for p, v in _LOOK_BAD])
def test_each_malformed_look_field_is_refused(path, value):
    _lp, block, kw = _v2()
    assert _look_refused(MAN, block, kw, path, value)


def check_look_refusals(MM):
    _lp, block, kw = _v2()
    assert all(_look_refused(MM, block, kw, path, value) for path, value in _LOOK_BAD)


def test_an_image_named_for_another_binding_is_refused_and_fade_and_fold_validate_when_present():
    _lp, block, kw = _v2()
    b = json.loads(json.dumps(block))
    ims = b["look"]["images"]
    name = next(iter(ims))
    ims[name.replace("ff9_prop_page_", "ff9_prop_page_1")] = ims.pop(name)
    with pytest.raises(ValueError, match="not named for its binding"):
        _doc(b, kw)
    node = next(iter(block["nodes"]))
    good = dict(block, look=dict(block["look"], fade={node: [[1, 1000], [2, 640], [5, 4000]]},
                                 fold={k: 0 for k in ("quads", "targets", "weighted_tracks", "refused_families",
                                                      "refused_quads")}))
    assert MAN.loads(MAN.dumps(_doc(good, kw)))["props"]["look"]["fade"][node][1] == [2, 640]
    check_fade_refusals(MAN)


def check_fade_refusals(MM):
    """THE FADE LAW's runs in the sidecar (CI item 13's validator half): a prop node's name -> change-only [frame,
    permille 0-4000] on increasing frames. A repeated permille, a name that is no prop node of the cast, a frame not
    after the previous, a permille past 4000 -- each refused; the faithful block round-trips."""
    _lp, block, kw = _v2()
    node = next(iter(block["nodes"]))
    assert MM.loads(MM.dumps(_doc(block, kw, MM)))["props"]["look"]["fade"] == block["look"]["fade"]
    for fade, why in (({node: [[1, 1000], [2, 640], [5, 640]]}, "change-only"),
                      ({node.replace("ff9_prop_", "ff9_prop_9"): [[1, 640]]}, "no prop node"),
                      ({node: [[2, 1000], [2, 640]]}, "increasing frames"),
                      ({node: [[2, 4001]]}, "0-4000")):
        b = json.loads(json.dumps(block))
        b["look"]["fade"] = fade
        with pytest.raises(ValueError, match=why):
            _doc(b, kw, MM)


def _all_15bpp():
    """A ring every face of which is drawn on the 15bpp page: an all-grey look cast (no look material)."""
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), tpage=TP15, clut=CLA))
    return _v2(w.cap(), effect=999)


def check_gamma(MM):
    """THE GAMMA CAST: a v2 sidecar is Raw exactly when its look writes a look material -- Standard with one (a
    textured face, or untextured ones alone), or Raw on an all-grey look cast (all 15bpp), is refused; version 1 is
    left as R5b wrote it."""
    lp, block, kw = _v2()
    assert lp.look_materials > 0
    with pytest.raises(ValueError, match="THE GAMMA CAST"):
        _doc(block, kw, MM, view_transform="Standard")
    glp, gblock, gkw = _all_15bpp()
    assert glp.look_materials == 0 and gkw["view_transform"] == "Standard"
    _doc(gblock, gkw, MM)
    with pytest.raises(ValueError, match="THE GAMMA CAST"):
        _doc(gblock, gkw, MM, view_transform="Raw")
    ulp, ublock, ukw = _v2(_world_untextured().cap(), effect=999)
    f = ublock["look"]["faces"]
    assert (f["vram"], f["none"]) == (0, 6) and ublock["look"]["images"] == {} and ukw["view_transform"] == "Raw"
    _doc(ublock, ukw, MM)
    with pytest.raises(ValueError, match="THE GAMMA CAST"):
        _doc(ublock, ukw, MM, view_transform="Standard")
    MM.make(effect=999, glb="x.glb", frame_start=1, frame_end=4, camera_node="c", props=TX._block(),
            view_transform="Raw")


def test_the_gamma_cast_rule_is_the_validators():
    check_gamma(MAN)


def check_swap(PM):
    """THE DISCLOSURE SWAP through ``PM.manifest_block``: on a look cast the look's lines take the place of R5b's
    placeholder line, its grey-kinds line first with its zero terms left out (an all-15bpp cast names only its kind);
    ``--no-look`` (no look) keeps R5b's line first, and the block is R5b's."""
    def block_of(cap, effect=211, look=True):
        pl, trs, lp, _k, g, _b = _look_doc(cap, effect=effect, look=look)
        return lp, PM.manifest_block(pl, trs, g, look=lp), (pl, trs, g)
    lp, block, _x = block_of(_band_world(never=(2,)).cap())
    say = block["disclosures"]
    assert P.PLACEHOLDER_LINE not in say and say[:len(lp.disclosures)] == lp.disclosures
    assert say[0] == "1 prop face(s) stay grey placeholders: 1 never drawn exactly"
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), tpage=TP15, clut=CLA))
    _glp, gblock, _x = block_of(w.cap(), effect=999)
    assert gblock["disclosures"][0].startswith("6 prop face(s) stay grey placeholders: 6 15bpp (they sample ")
    assert "never drawn" not in gblock["disclosures"][0] and P.PLACEHOLDER_LINE not in gblock["disclosures"]
    _lp, nblock, _x = block_of(_two_page_band().cap(effect=211))
    assert not any("stay grey" in s for s in nblock["disclosures"]), "no grey face: no grey line"
    _l, r5b, (pl, trs, g) = block_of(_two_page_band().cap(effect=211), look=False)
    assert r5b["disclosures"][0] == P.PLACEHOLDER_LINE and r5b["version"] == 1 and "look" not in r5b
    assert r5b == P.manifest_block(pl, trs, g), "--no-look: R5b's block"


def test_the_disclosure_swap():
    check_swap(P)


def test_the_looks_disclosures_each_only_where_its_count_is(tmp_path):
    """Disclosures 7 (the unfaded stored colour), 9 (the viewer), 10 (THE GAMMA CAST), 13 (THE FLAG RULE), 14
    (coverage) and 15 (the scope): each where its count is > 0, never elsewhere."""
    lp, _b, _kw = _v2()
    say = lp.disclosures
    for start in ("each of the 6 look face(s) shows its stored colour", "viewer differences on the 6 textured",
                  "6 face(s) blend as only the add-on draws them", "the cast is gamma-space (THE GAMMA CAST)"):
        assert any(s.startswith(start) for s in say), start
    assert not any(s.startswith(("the look's laws were measured", "coverage:")) or "no-cull face-draw" in s
                   or "multi-bone" in s for s in say)
    w = World([_ring()])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), tpage=TP15, clut=CLA))
    grey = _plan(w.cap(), effect=999)[2].disclosures
    assert not any(s.startswith(("each of the", "viewer differences", "the cast is gamma-space")) or "blend as only"
                   in s for s in grey), "an all-grey look writes no look material"
    cap = _two_page_band().cap(effect=211)
    cap.manifest["roll"], cap.manifest["caster"] = 1, "enemy"
    assert "the look's laws were measured on roll 0 with the player caster only; this cast is roll 1, enemy caster" \
        in _plan(cap)[2].disclosures


def test_the_dither_is_disclosed_only_on_textured_opaque_faces():
    """THE DITHER (disclosure 9's last clause): the add-on renders a textured OPA face DITHERED (THE DEPTH LAW), so a
    cast with textured opaque faces names them; one whose textured faces are all additive does not."""
    say = _v2()[0].disclosures
    nine = [s for s in say if s.startswith("viewer differences on the 6 textured")]
    assert len(nine) == 1 and "EEVEE dithers the partly transparent edge texels of the 4 textured opaque face(s)" \
        in nine[0] and "(THE DITHER: " in nine[0]

    def add_only(k, pts, r):
        return _pk(0x2E, pts, uv=_uv(k), clut=CLB, tpage=_tpage(9, 0, 0, abr=1), rgb=(_col(0, k),))
    say = _plan(_band_world(dress=add_only).cap(effect=211))[2].disclosures
    nine = [s for s in say if s.startswith("viewer differences on the 6 textured")]
    assert len(nine) == 1 and "THE DITHER" not in nine[0], "no textured opaque face: nothing dithered"


def _world_point(row, m):
    """The world point (draw matrix the identity) whose VIEW position at ``row``'s camera is ``m`` -- the camera's
    rotation transposed (``P.project``'s ``compose`` then ``>> 12``, run backwards)."""
    mr, mt = gte.matrix_from_words(CAMS[row]["M"])
    return tuple(round(sum(mr[i][j] * (m[i] - mt[i]) for i in range(3)) / 4096.0) for j in range(3))


def _back_quad(row, corners):
    """Four VIEW corners -> world vertices of a quad shown BACK at ``row`` (its corner order flipped if needed)."""
    pts = [_world_point(row, c) for c in corners]
    scr = P.project(CAMS[row], ((*IDENT, 0, 0, 0),), [0] * 4, pts)
    return pts if P._cross(scr) < 0 else [pts[1], pts[0], pts[3], pts[2]]


def check_flag_rule(M):
    """THE FLAG RULE's count: a no-cull face shown BACK on every key that the game never draws (face 5) -- the face flag
    writes it double-sided, so the viewer shows what the game did not draw; drawn (the alias world as built), it is
    tied and not counted, and a culled face shown back (face 6) never is. Nor is a face out of view: a second ring
    drawn on row 1 alone holds two undrawn no-cull quads shown back by their integer winding, informative, one wholly
    BEHIND the eye (its corners project small, never to the clamp: the GTE's saturated divide) and one in front but
    off the PSX plane (x 416-467)."""
    v, f = _ring(5)
    q = f[0][1]
    back = q if _turned_away(v, q, 1) else (q[1], q[0], q[3], q[2])
    v2, f2 = _ring(6)
    n = len(v2)
    behind = _back_quad(1, [(-50, -50, -300), (50, -50, -300), (-50, 50, -300), (50, 50, -300)])
    off = _back_quad(1, [(1000, -100, 1000), (1200, -100, 1000), (1000, 100, 1000), (1200, 100, 1000)])
    w = World([(v, f + [("FT4", back, True), ("FT4", back, False)]),
               (v2 + behind + off, f2 + [("FT4", (n, n + 1, n + 2, n + 3), True),
                                         ("FT4", (n + 4, n + 5, n + 6, n + 7), True)])])
    for row in range(1, 5):
        w.draw(row, 0, lambda k, pts, r: None if k in (5, 6) else _tex()(k, pts, r))
    w.draw(1, 1, lambda k, pts, r: None if k >= 6 else _tex()(k, pts, r))
    scr = P.project(CAMS[1], ((*IDENT, 0, 0, 0),), [0] * 8, behind + off)
    b_scr, o_scr = scr[:4], scr[4:]
    assert all(p[2] <= 0 for p in b_scr) and P._informative_cross(b_scr) < 0
    assert all(0 <= p[0] < 320 and 0 <= p[1] < 240 for p in b_scr), "behind the eye, yet ON the plane"
    assert all(p[2] > 0 and 320 <= p[0] < 1023 for p in o_scr) and P._informative_cross(o_scr) < 0
    pl, _trs, lp = _plan(w.cap(), mod=M)
    assert sum(1 for d in pl.draws if d.row == 1) == 2, "both rings shown on row 1"
    assert lp.counts["face_draws"]["nocull_back_undrawn"] == 4
    assert any(s.startswith("4 no-cull face-draw(s) shown back were not drawn") for s in lp.disclosures)
    assert _plan(_world_alias().cap(), mod=M)[2].counts["face_draws"]["nocull_back_undrawn"] == 0


def test_the_flag_rule_counts_no_cull_faces_shown_back_the_game_did_not_draw():
    check_flag_rule(L)


def check_coverage(M):
    """Disclosure 14 reads the placement's own counts: identified of with_polys, and the polygon packets placed of
    placed + unplaced ([F]'s face coverage) -- said where either falls short: draws unidentified, or every draw
    identified but polygon packets left unplaced; never where both are whole."""
    cap = _two_page_band().cap(effect=211)
    pl = P.place(cap)
    frames = [k.frame for k in CAM.camera_track(cap.camera)[0]]
    trs = P.tracks(pl, frames)
    ide, placed = pl.counts["draws"]["identified"], pl.counts["claims"]["props"]

    def said(extra_draws, unplaced):
        pl.counts["draws"]["with_polys"] = ide + extra_draws
        pl.counts["unidentified"]["window_prims"] = unplaced
        return [x for x in M.plan(cap, pl, trs, frames, effect=211).disclosures if x.startswith("coverage:")]
    want = ("coverage: %d of %d prop draws that emitted polygons are identified (%.1f%%; THE SPLIT LAW's own count of "
            "heads with a polygon packet, carried from R5b and not recounted natively: R7), %d of %d of their polygon "
            "packets placed (%.1f%%)")
    assert said(2, 30) == [want % (ide, ide + 2, 100.0 * ide / (ide + 2), placed, placed + 30,
                                   100.0 * placed / (placed + 30))]
    assert said(0, 30) == [want % (ide, ide, 100.0, placed, placed + 30, 100.0 * placed / (placed + 30))], \
        "every draw identified, packets unplaced: still said"
    assert said(0, 0) == [], "whole coverage: nothing to say"


def test_coverage_is_the_split_laws_own_count():
    check_coverage(L)


def check_scope(M):
    """Disclosure 15's multi-bone line: a written family of more than one bone is said (the nine hold none), a cast
    of single-bone families never."""
    say = _plan(_two_bone_cast(), mod=M)[2].disclosures
    assert any(x.startswith("1 multi-bone prop(s): their look is exercised by synthetic tests only") for x in say)
    assert not any("multi-bone" in x for x in _plan(_two_page_band().cap(), mod=M)[2].disclosures)


def test_a_multi_bone_family_is_disclosed():
    check_scope(L)


# ---- THE SIGHTINGS: a binding's span, face_draws and frozen count over every face-draw the game drew it on
def _world_sighted():
    """Face 5 is face 0 again (co-located). Row 1 draws ONE packet there, on page B: face 0 claims it (Draw.ties claims
    each packet once). Rows 2-4 draw two, page A then page B: face 0 ties A (its modal), face 5 B (its modal). So page
    B's exact ties on a face WEARING it start on row 2 -- its frame -- while the game drew page B at face 5's corners
    from row 1 (a SIGHTING, before the frame). Row 5 draws page A alone there: a packet of ANOTHER binding at face 5's
    corners (and row 1's page B one at face 0's) is no sighting of the face's own. Row 2's DR_MOVE rewrites face 5's
    uv box on page B."""
    v, f = _ring(5)
    w = World([(v, f + [("FT4", f[0][1], True)])])

    def dress(row):
        def d(k, pts, r):
            if k == 5:
                return None
            if k == 0:
                b = _pk(0x2C, pts, uv=_uv(0), clut=CLB, tpage=TPB, rgb=(_col(0, 0),))
                return [b] if row == 1 else [_tex()(0, pts, r)] if row == 5 else [_tex()(0, pts, r), b]
            return _tex()(k, pts, r)
        return d
    for row in range(1, 6):
        w.draw(row, 0, dress(row))
    return w, w.cap(ops=BASE_OPS + ((2, "dr_move", (700, 100, 4, 16, 576, 0), None),))


def check_sightings(M):
    w, cap = _world_sighted()
    pl, _trs, lp = _plan(cap, mod=M)
    d1 = next(d for d in pl.draws if d.row == 1)
    assert 0 in d1.ties and 5 not in d1.ties
    fs = _faces(w, pl, lp, 0)
    assert (fs[0].binding, fs[5].binding) == ((TPA & 0x19F, CLA), (TPB & 0x19F, CLB))
    b = next(b for b in lp.bindings if b.clut == CLB)
    assert (b.row, b.frame) == (2, 3), "THE REFERENCE-FRAME LAW: the first exact face-draw on a face wearing it"
    assert b.span == (2, 5) and b.face_draws == 4, "the row-1 sighting counts, row 5's page A at face 5 does not"
    assert b.frozen == 1 and (b.changes, b.versions) == (1, 2), "row 1 drew texels the page at its frame no longer has"
    a = next(b for b in lp.bindings if b.clut == CLA and (b.tpage, b.clut) == fs[0].binding)
    assert a.span == (2, 6) and a.face_draws == 24 and a.frozen == 0, \
        "page A: faces 1-4 on row 1, faces 0-4 on rows 2-5 -- row 1's page B packet at face 0 is no sighting of A"


def test_the_sightings_a_bindings_span_and_frozen_count_read_every_face_draw_the_game_drew_it_on():
    check_sightings(L)


def _world_sight_alias():
    """A ring of five (no-cull, page A) and three faces on page B: Y (5, no-cull) and X (6, CULLED) on one quad, the
    same corners in the same order, and Z (7, CULLED) on its own. Rows 1-3 draw the ring as built (Y, X, Z front), rows 4-5
    turned half a turn (Y, X, Z shown BACK). Each row draws ONE packet at Y / X's corners, Y's (Y claims it: X binds by
    THE GATE-EXACT FALLBACK on rows 1-3 alone), and Z's own packet on every row -- tied exactly on rows 4-5 too, where
    the plugin culls Z (the game drew it here; an ALIAS for the whole-row test, which only THE EXACT TIES keep)."""
    v, f = _ring(7)
    q, q2 = (c if not _turned_away(v, c, 1) else (c[1], c[0], c[3], c[2]) for c in (f[5][1], f[6][1]))
    half = TI._rot(math.pi)
    for c in (q, q2):
        assert all(not _turned_away(v, c, row) for row in (1, 2, 3))
        assert all(_turned_away(v, c, row, r9=half) for row in (4, 5))
    w = World([(v, f[:5] + [("FT4", q, True), ("FT4", q, False), ("FT4", q2, False)])])

    def dress(k, pts, r):
        if k == 6:
            return None
        if k in (5, 7):
            return _pk(0x2C, pts, uv=_uv(k), clut=CLB, tpage=TPB, rgb=(_col(0, k),))
        return _tex()(k, pts, r)
    for row in range(1, 6):
        w.draw(row, 0, dress, r9=IDENT if row < 4 else half)
    return w


def check_sightings_alias(M):
    """THE SIGHTINGS' ALIAS RULE and its EXACT TIES: page B's sightings are Y's five, X's three (rows 1-3: on rows 4-5
    the plugin culls X, so Y's packet at its corners is no sighting of X) and Z's five (rows 4-5 its exact ties, which
    the whole-row test, culling Z there, does not find)."""
    w = _world_sight_alias()
    pl, _trs, lp = _plan(w.cap(), mod=M)
    fs = _faces(w, pl, lp, 0)
    bb = (TPB & 0x19F, CLB)
    assert [fl.binding for fl in fs[5:]] == [bb] * 3 and (fs[5].fallback, fs[6].fallback, fs[7].fallback) == \
        (False, True, False)
    for row in (4, 5):
        d = next(d for d in pl.draws if d.row == row)
        assert 5 in d.ties and 6 not in d.ties and 7 in d.ties, "Y claims the shared packet, Z its own, though culled"
    (b,) = [b for b in lp.bindings if (b.tpage, b.clut) == bb]
    assert b.span == (2, 6) and b.face_draws == 13, "Y 5 + X 3 + Z 5"


def test_the_sightings_alias_rule_and_the_exact_ties_it_misses():
    check_sightings_alias(L)


# ============================================================================ R5c S8: THE FADE LAW (CI item 13)
#: THE FADE WORLD: each row's factor (the game's per-draw fade on its packets) -- row 4's packets are all one pixel
#: off (no exact tie: no qualifying channel, it HOLDS), row 5's gouraud face has one outlier corner
FADE_ROWS = {1: 1.0, 2: 0.5, 3: 0.5, 4: 0.25, 5: 0.8, 6: 0.8}
FADE_HOLD_ROW, FADE_OUTLIER_ROW = 4, 5
#: faces 0-3 flat with two DARK stored channels (under FADE_MIN_CHANNEL: their packets read 255 there, a ratio of
#: ~32), face 4 gouraud
FADE_DARK, FADE_GOURAUD = (200, 8, 8), (100, 100, 100)


def _fade_world():
    """THE FADE WORLD: a ring of five faces on page A -- four flat FT4 whose stored colour is :data:`FADE_DARK` (two
    channels of three dark: without THE FADE LAW's channel floor the dark ratios are the median), one gouraud G4 whose
    pool is :data:`FADE_GOURAUD` -- drawn on rows 1-6, each packet the stored colour times its row's factor
    (:data:`FADE_ROWS`; a dark channel 255), row 4's packets one pixel off, row 5's gouraud corner 3 white (one
    qualifying outlier: a mean moves, the median does not)."""
    v, f = _ring(5)
    f = [("FT4", f[k][1], True) for k in range(4)] + [("G4", f[4][1], True)]
    w = World([(v, f)])
    w.w.blob = _paint(w.w.blob, w.w.bases, colour=lambda g, k, j: FADE_DARK if k < 4 else FADE_GOURAUD)
    w.w.records = [PS.record(w.w.blob, b, enc=PS.enc_of(w.w.blob, b)) for b in w.w.bases]

    def dress(k, pts, r):
        kr = FADE_ROWS[r]
        at = _nudged(pts) if r == FADE_HOLD_ROW else pts
        if k < 4:
            return _pk(0x2C, at, uv=_uv(k), clut=CLA, tpage=TPA, rgb=((min(255, round(FADE_DARK[0] * kr)), 255, 255),))
        cs = [tuple(min(255, round(x * kr)) for x in FADE_GOURAUD)] * 4
        if r == FADE_OUTLIER_ROW:
            cs[3] = (255, 255, 255)
        return _pk(0x3C, at, uv=_uv(k), clut=CLA, tpage=TPA, rgb=cs)
    for row in FADE_ROWS:
        w.draw(row, 0, dress)
    return w


def check_fade(M):
    """CI item 13, THE FADE LAW: k per draw is the MEDIAN of packet / stored over the exact ties' channels whose STORED
    value is >= 16, both sides at the face's corners; permille clamped 0..4000; the runs change-only; a draw with no
    qualifying channel HOLDS the node's previous k; the plan's own counts; the sidecar round-trips."""
    # the ratio itself: both sides at the face's corners (a flat side's one colour at every corner), dark channels out
    flat, gour = ((100, 40, 8),) * 4, ((50, 20, 200), (50, 20, 200), (100, 40, 200), (25, 10, 200))
    assert M.fade_ratios(flat, gour) == [0.5, 0.5, 0.5, 0.5, 1.0, 1.0, 0.25, 0.25], "every corner, never channel 3"
    assert M.fade_permille(5.0) == M.FADE_MAX == 4000 and M.fade_permille(-0.1) == 0 and M.fade_permille(0.6404) == 640
    assert M.fade_runs([(1, 1000), (2, 500), (3, 500), (4, None), (5, 800)]) == [(1, 1000), (2, 500), (5, 800)]
    assert M.fade_runs([(7, None), (8, 640)]) == [(7, 1000), (8, 640)], "the first key holds 1000"
    cap, pl, trs, frames = _plan_args(_fade_world().cap())
    lp = M.plan(cap, pl, trs, frames, effect=211)
    (t,) = trs
    frame = {r: int(cap.camera[r]["frame"]) for r in FADE_ROWS}
    assert sum(d is not None for d in t.draws) == 6, "one node, shown on the six rows"
    assert next(d for d in t.draws if d is not None and d.row == FADE_HOLD_ROW).ties, "row 4 drawn, tied within 1 px"
    assert lp.fade == {t.name: [(frame[1], 1000), (frame[2], 500), (frame[5], 800)]}, lp.fade
    assert lp.counts["fade"] == {"nodes": 1, "node_keys": 6, "faded": 5, "keys": 3, "held": 1, "face_draws": 25,
                                 "within_one": 4}, lp.counts["fade"]
    assert any("4 of 25 look face-draw(s) (16.0%) match the colour the game drew within one byte" in s
               and "5 of 6 shown node-keys faded" in s for s in lp.disclosures)
    # the sidecar: keyed by the node's stamped name, round-tripped through the validator
    _lp, block, kw = _v2(_fade_world().cap())
    (node,) = block["nodes"]
    assert block["look"]["fade"] == {node: [[frame[1], 1000], [frame[2], 500], [frame[5], 800]]}
    assert MAN.loads(MAN.dumps(_doc(block, kw)))["props"]["look"]["fade"] == block["look"]["fade"]


def test_the_fade_law():
    check_fade(L)


def test_a_plan_without_the_fade_writes_the_stored_colour_and_says_so():
    _pl, _trs, lp = _plan(_fade_world().cap(), fade=False)
    assert lp.fade is None and "fade" not in lp.counts and "fade" not in lp.block()
    assert any(s.startswith("each of the 5 look face(s) shows its stored colour on every key") for s in lp.disclosures)


def check_fade_names(PM):
    """The sidecar's fade runs are keyed by the nodes' names as the document holds them (view-only stamped): what the
    add-on finds them by; an unstamped key is no prop node of the cast and the validator refuses it."""
    pl, trs, lp, _keys, g, _blob = _look_doc(_fade_world().cap())
    block = PM.manifest_block(pl, trs, g, look=lp)
    assert set(block["look"]["fade"]) == set(block["nodes"]) and all(G.VIEW_NAME_MARK in n for n in block["nodes"])
    MAN.validate({**MAN.make(effect=211, glb="x_cast.glb", frame_start=1, frame_end=8, camera_node=GLB.CAMERA_NODE,
                             view_transform=lp.view_transform), "props": block})


def test_the_fade_is_keyed_by_the_stamped_node_names():
    check_fade_names(P)
    lp = _plan(_fade_world().cap())[2]
    with pytest.raises(L.LookError, match="does not hold"):
        lp.block(names={})


# ============================================================================ R5c S9: THE FOLD WEIGHT LAW (CI item 14)
#: a culled FT4 BOWTIE in the plane z = 0 (its c3 across the c1 c2 diagonal from c0): its two Z-order triangles are
#: wound opposite ways from ANY view -- the plugin draws it where its first triangle is front (its second then back: a
#: B event) and culls it where the first is back (its second front: an A event)
BOWTIE = ((0, 0, 0), (400, 0, 0), (0, 400, 0), (-200, -200, 0))
#: half a turn about y (det +1: no mirror): every face's screen winding turned round
TURNED = (-PS.ONE, 0, 0, 0, PS.ONE, 0, 0, 0, -PS.ONE)
#: a mirror in x (det -1: THE MIRROR LAW's own track, wound the other way)
MIRROR_X = (-PS.ONE, 0, 0, 0, PS.ONE, 0, 0, 0, PS.ONE)


def _bowtie_geom(shared=False):
    """A no-cull ring (the GEOM's identification, drawn whatever the view) and the culled bowtie, its last face;
    ``shared``: a no-cull BAND in the ring's place (its faces share their vertices: the corner total is no vertex
    count, so the GEOM can be EXPLODED)."""
    v, f = _band() if shared else _ring(6)
    at = len(v)
    return v + list(BOWTIE), f + [("FT4", (at, at + 1, at + 2, at + 3), False)], len(f)


def _plugin_dress(q):
    """The plugin's cull, as the test writes it: the bowtie's packet only where its first triangle is front."""
    def dress(k, pts, r):
        if k == q and P._cross(pts) <= 0:
            return None
        return _pk(0x2C, pts, uv=_uv(k), clut=CLA, tpage=TPA, rgb=(_col(0, k),))
    return dress


def _fold_world(rows=((1, IDENT), (2, TURNED)), q_on=True):
    """THE FOLD WORLD: the bowtie GEOM drawn on ``rows`` (row -> its draw's rotation words), the bowtie culled as the
    plugin culls it (``q_on`` False: never drawn at all, an A event alone where it turns away)."""
    v, f, q = _bowtie_geom()
    w = World([(v, f)])
    dress = _plugin_dress(q)
    for row, r9 in rows:
        w.draw(row, 0, dress if q_on else (lambda k, pts, r: None if k == q else dress(k, pts, r)), r9=r9)
    return w, q


def _shown_ties(t, q):
    """Per SHOWN key of track ``t``: whether its draw ties quad ``q``."""
    return [q in d.ties for d in t.draws if d is not None]


def _shown_keys(t):
    return [k for k, d in enumerate(t.draws) if d is not None]


def check_fold(M, PM=P):
    """CI item 14, THE FOLD WEIGHT LAW on THE FOLD WORLD: the bowtie drawn (tied, its second triangle back: B) on the
    first key and culled (untied, its second front: A) on the second is a fold quad -- its first triangle on its own
    material, its SECOND on that material's double-sided ``|fold`` twin on a COPY c3' of c3 (c3's attributes, at c3's
    rest), one POSITION target ``fold_q<face>`` moving c3' onto c1 and nothing else, its weight STEP 0 then 1; the
    sidecar's ``props.look.fold`` counts; disclosure 11."""
    w, q = _fold_world()
    cap = w.cap()
    pl, trs, lp, keys, g, blob = _look_doc(cap, mod=M, PM=PM)
    (t,) = trs
    assert _shown_ties(t, q) == [True, False], "the plugin's cull: drawn on the first key, culled on the second"
    k0, k1 = _shown_keys(t)
    fi = t.family
    fam = pl.families[fi]
    assert lp.folds == {(fi, False): M.FoldPlan((q,))}
    assert M.FoldPlan((q,)).weights(t.draws[k0]) == (0.0,) and M.FoldPlan((q,)).weights(t.draws[k1]) == (1.0,)
    fo = lp.counts["fold"]
    assert {k: fo[k] for k in L.FOLD_COUNTS} == {"quads": 1, "targets": 1, "weighted_tracks": 1, "refused_families": 0,
                                                 "refused_quads": 0}
    assert fo["events_A"] == 1 and fo["events_B"] == 1
    mesh = _mesh_of(g, t.name)
    prims = mesh["primitives"]
    mats = [g["materials"][p["material"]] for p in prims]
    fold_prims = [p for p, m in zip(prims, mats) if (m.get("extras") or {}).get("ff9_fold")]
    assert len(fold_prims) == 1 and len(prims) == 3, "the no-cull ring, the bowtie's first triangle, its fold twin"
    fm = g["materials"][fold_prims[0]["material"]]
    base_m = next(m for m in mats if m["name"] + "_fold" == fm["name"])
    assert fm["doubleSided"] is True and base_m["doubleSided"] is False
    assert {k: v for k, v in fm["extras"].items() if k != "ff9_fold"} == base_m["extras"], "the twin's every extra"
    (tri,) = [tuple(x[0] for x in _dec(g, blob, fold_prims[0]["indices"]))[i:i + 3] for i in range(0, 3, 3)]
    pos = [tuple(p) for p in _dec(g, blob, prims[0]["attributes"]["POSITION"])]
    assert len(pos) > fam.n_vert
    c1, c2, c3 = fam.corners[q][1], fam.corners[q][2], fam.corners[q][3]
    copy = tri[2]
    assert copy >= fam.n_vert and tri[:2] == (c1, c2), "THE WINDING RULE's (c1, c2, c3), c3 on its copy"
    assert TX._close([pos[copy]], [pos[c3]], 1e-6), "c3' at c3's rest"
    uv = _dec(g, blob, prims[0]["attributes"]["TEXCOORD_0"])
    col = _dec(g, blob, prims[0]["attributes"]["COLOR_0"])
    assert uv[copy] == uv[c3] and col[copy] == col[c3], "c3' wears c3's key"
    for p in prims:
        assert len(p["targets"]) == 1 and p["targets"][0] == prims[0]["targets"][0], "on every primitive"
    delta = _dec(g, blob, prims[0]["targets"][0]["POSITION"])
    moved = [i for i, d in enumerate(delta) if any(x != 0.0 for x in d)]
    assert moved == [copy] and TX._close([[pos[copy][i] + delta[copy][i] for i in range(3)]], [pos[c1]], 1e-5)
    assert mesh["extras"]["targetNames"] == [P.FOLD_TARGET % q] and mesh["weights"] == [0.0]
    assert mesh["extras"]["ff9_fold"] == 1
    # the weights: STEP, on the node's own input, 0 where the draw ties the quad, 1 where it does not
    doc = TX.Doc(g, blob)
    node = doc.node(t.name)
    assert [doc.value(node, "weights", keys[k].frame) for k in (k0, k1)] == [[0.0], [1.0]]
    assert doc.value(node, "weights", keys[0].frame) == [0.0], "a hidden key before the first holds the first's"
    # the sidecar and disclosure 11
    block = P.manifest_block(pl, trs, g, look=lp)
    assert block["look"]["fold"] == {k: fo[k] for k in L.FOLD_COUNTS}
    MAN.validate(_doc(block, dict(effect=211, glb="x_cast.glb", frame_start=keys[0].frame, frame_end=keys[-1].frame,
                                  camera_node=GLB.CAMERA_NODE, view_transform=lp.view_transform)))
    assert any(s.startswith("THE FOLD: 1 culled quad(s)") and "(1 on 1 node(s))" in s for s in lp.disclosures)


def test_the_fold_weight_law():
    check_fold(L)


def check_fold_b_only(M):
    """A quad the plugin draws on every key with its second triangle back (B events alone) is a fold quad whose weight is
    0 throughout: the second triangle never collapsed, shown either side as the GPU draws it."""
    w, q = _fold_world(rows=((1, IDENT), (2, IDENT), (3, IDENT)))
    pl, (t,), lp, keys, g, blob = _look_doc(w.cap(), mod=M)
    assert _shown_ties(t, q) == [True, True, True] and lp.counts["fold"]["events_B"] == 3
    assert lp.counts["fold"]["events_A"] == 0 and lp.folds == {(t.family, False): M.FoldPlan((q,))}
    doc = TX.Doc(g, blob)
    assert [doc.value(doc.node(t.name), "weights", k.frame) for k in keys] == [[0.0]] * len(keys)


def test_a_b_only_quad_is_shown_double_sided_on_every_key():
    check_fold_b_only(L)


def test_a_quad_never_folded_keeps_r5bs_primitives():
    """A plan made without the fold writes every culled quad as R5b did -- both triangles on the face's material,
    no target, no weights -- and a cast without a fold event folds nothing."""
    w, q = _fold_world()
    pl, (t,), lp, keys, g, blob = _look_doc(w.cap())
    cap = w.cap()
    _c, pl0, trs0, frames = _plan_args(cap)
    lp0 = L.plan(cap, pl0, trs0, frames, effect=211, fold=False)
    g0, _b0 = GLB.cast_document(CAM.camera_track(cap.camera)[0], effect=211, props=functools.partial(
        P.attach, pl=pl0, trs=trs0, key_frames=frames, look=lp0.look()))
    m0 = _mesh_of(g0, trs0[0].name)
    assert len(m0["primitives"]) == 2 and "targets" not in m0["primitives"][0] and "weights" not in m0
    assert not any(c["target"]["path"] == "weights" for c in g0["animations"][0]["channels"])
    assert not any(s.startswith("THE FOLD") for s in lp0.disclosures)


def test_a_mirrored_track_folds_on_its_own_mesh():
    """THE MIRROR LAW's track (a negative determinant) is its own mesh, wound the other way: its fold quad is planned
    on (family, True) and written there, its weights its own draws'."""
    w, q = _fold_world(rows=((1, IDENT), (2, MIRROR_X), (3, IDENT), (4, MIRROR_X)))
    pl, trs, lp, keys, g, blob = _look_doc(w.cap())
    by = {t.mirrored: t for t in trs}
    assert set(by) == {False, True}
    fi = by[False].family
    assert set(lp.folds) == {(fi, False), (fi, True)}
    assert lp.counts["fold"]["quads"] == 1 and lp.counts["fold"]["targets"] == 2
    doc = TX.Doc(g, blob)
    for mir, t in by.items():
        mesh = _mesh_of(g, t.name)
        assert mesh["extras"]["ff9_mirrored"] is mir and mesh["extras"]["targetNames"] == [P.FOLD_TARGET % q]
        node = doc.node(t.name)
        for k, d in enumerate(t.draws):
            if d is not None:
                assert doc.value(node, "weights", keys[k].frame) == [0.0 if q in d.ties else 1.0]
    # the mirror turns the screen round: where the plain track's draw is tied, the mirrored one's is not
    assert {_shown_ties(by[False], q)[0], _shown_ties(by[True], q)[0]} == {True, False}


def _leftover_world():
    """R1'S LEFTOVER: THE FOLD WORLD's bowtie drawn on BOTH rows (the plugin's cull overridden: tied on its turned row
    too, its first triangle back -- a fold quad by its B event on row 1, its second triangle front there) beside a
    culled quad whose four vertices coincide (tied on both rows, both triangles edge-on: no event, no fold)."""
    v, f, q = _bowtie_geom()
    at = len(v)
    v, f = v + [(60, 90, 0)] * 4, f + [("FT4", (at, at + 1, at + 2, at + 3), False)]
    w = World([(v, f)])
    for row, r9 in ((1, IDENT), (2, TURNED)):
        w.draw(row, 0, lambda k, pts, r: _pk(0x2C, pts, uv=_uv(k), clut=CLA, tpage=TPA, rgb=(_col(0, k),)), r9=r9)
    return w, q, len(f) - 1


def check_leftover(M):
    """R1'S LEFTOVER as the viewer shows it (the R5c review: disclosure 11 said every leftover quad-draw shows its
    second triangle alone; ef227's 27 are edge-on both ways and show nothing): the bowtie's turned draw shows its
    second triangle (its fold twin, two-sided), the collapsed quad's two draws nothing."""
    w, q, z = _leftover_world()
    pl, trs, lp = _plan(w.cap(), mod=M)
    (t,) = trs
    assert all(q in d.ties and z in d.ties for d in t.draws if d is not None), "both tied on both rows"
    assert lp.folds == {(t.family, False): M.FoldPlan((q,))}
    fo = lp.counts["fold"]
    assert (fo["leftover"], fo["leftover_edge"], fo["leftover_shown"], fo["leftover_nothing"]) == (3, 2, 1, 2), fo
    assert any("3 quad-draw(s) the game drew while the kit's integer first triangle is back or edge-on (2 edge-on): 1 "
               "show their second triangle alone, 2 show nothing" in s for s in lp.disclosures), lp.disclosures


def test_r1s_leftover_is_disclosed_by_what_the_viewer_shows_of_it():
    check_leftover(L)


def _bowtie_moved_world():
    """THE FOLD WORLD's GEOM drawn by its pool on rows 1-2 and by a MOVED record (every vertex 150 units along x: a
    snapshot target) on rows 3-4, turned round on the even rows."""
    v, f, q = _bowtie_geom()
    w = World([(v, f)])
    base = w.w.bases[0]
    pool = PS.container_positions(w.w.blob, base)
    moved = [(x + 150, y, z) for x, y, z in pool]
    recs = [w.w.records[0], PS.record(w.w.blob, base, enc=PS.enc_of(w.w.blob, base), positions=moved)]
    dress = _plugin_dress(q)
    lay = {}
    for row, (rec, pos, r9) in {1: (0, pool, IDENT), 2: (0, pool, TURNED), 3: (1, moved, IDENT),
                                4: (1, moved, TURNED)}.items():
        bodies = PS.draw_packets(CAMS[row], [(r9, (0, 0, 0))], pos, w.w.faces(0))
        out = [x for k, b in enumerate(bodies) if (x := dress(k, _corners(b), row)) is not None]
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M((0, 0, 0), r9), "slots": [(4, rec)]}, {"packets": out}]
    return _set_vram(PS.arena_cast(w.w.blob, recs, lay, n=ROWS, effect=211)), q


def _bowtie_exploded_world():
    """THE FOLD WORLD's GEOM, its ring a shared band, EXPLODED (its record the corner expansion: 28 corners, not its 16
    vertices), drawn on rows 1-3, turned round on row 2."""
    v, f, q = _bowtie_geom(shared=True)
    w = World([(v, f)])
    base = w.w.bases[0]
    first = PS.container_positions(w.w.blob, base, exploded=True)
    rec = PS.record(w.w.blob, base, enc=PS.enc_of(w.w.blob, base), positions=first, exploded=True)
    faces = PS.geom_faces(w.w.blob, base, True)
    dress = _plugin_dress(q)
    lay = {}
    for row, r9 in ((1, IDENT), (2, TURNED), (3, IDENT)):
        bodies = PS.draw_packets(CAMS[row], [(r9, (0, 0, 0))], first, faces)
        out = [x for k, b in enumerate(bodies) if (x := dress(k, _corners(b), row)) is not None]
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M((0, 0, 0), r9), "slots": [(4, 0)]}, {"packets": out}]
    return _set_vram(PS.arena_cast(w.w.blob, [rec], lay, n=ROWS, effect=211)), q


def check_fold_refused(M, world="snapshot"):
    """THE FOLD WEIGHT LAW plans NO fold in a family whose mesh carries snapshot targets (plain: a moved record) or that
    is exploded: R5b's fold split stands there -- both triangles on the face's material, no fold target --, counted in
    ``fold.refused_families`` / ``refused_quads``, disclosed, and the cast is written."""
    cap, q = _bowtie_moved_world() if world == "snapshot" else _bowtie_exploded_world()
    pl, trs, lp, keys, g, blob = _look_doc(cap, mod=M)
    (t,) = trs
    fam = pl.families[t.family]
    assert fam.exploded is (world == "exploded")
    fo = lp.counts["fold"]
    assert lp.folds == {} and fo["quads"] == fo["targets"] == fo["weighted_tracks"] == 0
    assert fo["refused_families"] == 1 and fo["refused_quads"] == 1, fo
    mesh = _mesh_of(g, t.name)
    assert not any((g["materials"][p["material"]].get("extras") or {}).get("ff9_fold") for p in mesh["primitives"])
    assert not any(n.startswith("fold_q") for n in (mesh.get("extras") or {}).get("targetNames") or ())
    if world == "snapshot":
        assert mesh["extras"]["targetNames"] == ["rec1"], "the snapshot's own target, as R5b writes it"
    assert any("1 culled quad(s) of 1 mesh(es) with snapshot targets, exploded or skinned across two bones keep a "
               "viewer's per-triangle culling" in s for s in lp.disclosures)
    assert P.manifest_block(pl, trs, g, look=lp)["look"]["fold"]["refused_quads"] == 1


@pytest.mark.parametrize("world", ("snapshot", "exploded"))
def test_no_fold_in_a_family_with_snapshot_targets_or_exploded(world):
    check_fold_refused(L, world)


class _ForcedFold(P.Look):
    """A look that hands EVERY family mesh a fold of ``quads``: what no planner path does (THE FOLD WEIGHT LAW refuses
    a snapshot or exploded family) -- ``_family_mesh``'s internal assertion must name it."""

    def __init__(self, quads):
        self.quads = quads

    def fold(self, fam_index, mirrored):
        return L.FoldPlan(self.quads)


@pytest.mark.parametrize("world, match", (("snapshot", "snapshot target"), ("exploded", "exploded family")))
def test_family_mesh_refuses_a_fold_handed_to_a_snapshot_or_exploded_family(world, match):
    cap, q = _bowtie_moved_world() if world == "snapshot" else _bowtie_exploded_world()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    with pytest.raises(ValueError, match=match):
        GLB.cast_document(keys, effect=211, props=functools.partial(P.attach, pl=pl, trs=trs, key_frames=frames,
                                                                     look=_ForcedFold((q,))))


def test_family_mesh_refuses_a_fold_quad_that_is_no_culled_quad():
    w, q = _fold_world()
    cap = w.cap()
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    with pytest.raises(ValueError, match="no culled quad"):
        GLB.cast_document(keys, effect=211, props=functools.partial(P.attach, pl=pl, trs=trs, key_frames=frames,
                                                                     look=_ForcedFold((0,))))


def test_fold_event():
    """The event of one quad at one draw: A (untied; second triangle front by >= 2; first back or edge-on), B (tied;
    second back by >= 2), else None -- out of view (behind the eye, off the plane) none."""
    bow = [(10, 10, 5), (50, 10, 5), (10, 50, 5), (-10, -10, 5)]           # first front, second back
    turned = [(x, -y + 60, z) for x, y, z in bow]                          # first back, second front
    assert L.fold_event(bow, True) == "B" and L.fold_event(bow, False) is None
    assert L.fold_event(turned, False) == "A" and L.fold_event(turned, True) is None
    flat = [(10, 10, 5), (50, 10, 5), (10, 50, 5), (50, 50, 5)]            # a plain quad: neither
    assert L.fold_event(flat, True) is None and L.fold_event(flat, False) is None
    assert L.fold_event([(x, y, -1) for x, y, _z in bow], True) is None, "behind the eye"
    assert L.fold_event([(x + 1000, y, z) for x, y, z in bow], True) is None, "off the plane"


# ---------------------------------------------------------------------------------------------- item 15
#: THE MUTATION SWEEP: copies of look.py with one rule broken -> (the text replaced, its replacement); each is caught
#: by its check (:data:`CHECKS`). The writer's (S4: uv without +0.5, v flipped, COLOR_0 from packets, grey with stored
#: colour, the sampler at a fixed index, textured OPA blended) close the list; FIRST-KEY off is props.py's
#: (:data:`PROPS_MUTANTS`).
MUTANTS = {
    "no_exact_filter": ("            if P.packet_corners(cap.prims[pi][2]) != corners:\n                inexact.add",
                        "            if False:\n                inexact.add"),
    "own_abr_class": ("                out[i] = m[0]\n",
                      "                out[i] = _drawn(m[0].textured, m[0].blend, ABR_ALPHA[tmp] if code & 2 else OPA_ALPHA)\n"),
    "walk_state_ignored": ("                    page, abr = _page_bits(tp), (tp >> 5) & 3\n",
                           "                    page = _page_bits(tp)\n"),
    "textured_sets_walk": ("                tmp = (tp >> 5) & 3\n", "                tmp = abr = (tp >> 5) & 3\n"),
    "no_push_reset": ("                    meshes, unpushed = {}, []\n", "                    unpushed = []\n"),
    "codec_255_31": ("                    rgba = T.vram_page_rgba(mem, tp, cl)\n",
                     "                    rgba = bytes(x if k % 4 == 3 else x * 255 // 248 "
                     "for k, x in enumerate(T.vram_page_rgba(mem, tp, cl)))\n"),
    "clut_row_shifted": ("        clut, tpage = w[uvw[0]] >> 16, w[uvw[1]] >> 16\n",
                         "        clut, tpage = (w[uvw[0]] >> 16) + 0x40, w[uvw[1]] >> 16\n"),
    "uv_swapped": ("        uv = tuple((w[i] & 0xFF, (w[i] >> 8) & 0xFF) for i in uvw)\n",
                   "        uv = tuple(((w[i] >> 8) & 0xFF, w[i] & 0xFF) for i in uvw)\n"),
    "modal_first_draw": ("            top = max(cnt.items(), key=lambda kv: (kv[1], (-first[kv[0]][0], "
                         "-first[kv[0]][1])))[0]\n", "            top = recs[0][2]\n"),
    "frame_last_draw": ("        r_f = min(row for fk in wear[b]", "        r_f = max(row for fk in wear[b]"),
    "stored_pool_shift": ("            out.append(tuple(tuple(container[o + 4 * k:o + 4 * k + 3]) for k in f[\"col\"]))",
                          "            out.append(tuple(tuple(container[o + 4 * k + 4:o + 4 * k + 7]) "
                          "for k in f[\"col\"]))"),
    "stored_flat_arity": ('            out.append((tuple(f["rgb"]),) * len(f["v"]))',
                          '            out.append((tuple(f["rgb"]),))'),
    "sub_all_first": ('                s = "first" if 2 * n0 > len(recs) else "after"\n',
                      '                s = "first"\n'),
    "sub_never_first": ('                s = "first" if 2 * n0 > len(recs) else "after"\n',
                        '                s = "after"\n'),
    "color_ignored": ('    color = COLOR_DATA[settings["col_intensity"]]\n', "    color = 2.0\n"),
    "raw_out_of_key": ('        return "|".join((cull, self.kind, self.cls, "raw" if self.raw else "mod",',
                       '        return "|".join((cull, self.kind, self.cls, "mod",'),
    "15bpp_decoded": ('            elif depth in (2, 3):\n                kind = "15bpp"',
                      '            elif False:\n                kind = "15bpp"'),
    "raw_with_no_look_material": ('        return "Raw" if self.look_materials > 0 else "Standard"\n',
                                  '        return "Raw"\n'),
    "blur_rule_dropped": ('    if x < RT.BLUR_X:\n        return "BLUR"\n', '    if False:\n        return "BLUR"\n'),
    "fallback_off": ("        ks = need.get(d.family)\n", "        ks = None\n"),
    "fallback_whole_row": ("            pi = min((p for p in hits if p in own), default=None, "
                           "key=cap.prim_off.__getitem__)", "            pi = None"),
    "leftover_all_shown": ("                     if (c2 != 0 if fk in folds_out and q in folds_out[fk].quads "
                           "else c2 > 0))", "                     if True)"),
    "alias_rule_off": ('            if not fam.faces[fi].get("no_cull") and P._cross(corners) <= 0:\n',
                       "            if False:\n"),
    "frozen_never": ('                bp["frozen"] += not (', '                bp["frozen"] += 0 and not ('),
    "mesh_pool_unbounded": ("                if made == MESH_MAX:", "                if False:"),
    "mesh_limits_dropped": ("                fault = (m[1] + nv > _VERTICES_MAX or m[2] + ni > _INDICES_MAX or ",
                            "                fault = ("),
    "ark_swap_dropped": ("    if int(effect) == EF_ARK:\n", "    if False:\n"),
    "fire_multi_clamp_dropped": ("    p = PLAY_PARAM.get(FIRE_MULTI if effect >= PLAY_PARAM_LEN else effect, 0)\n",
                                 "    p = PLAY_PARAM.get(effect, 0)\n"),
    "decode_error_uncaught": ("                except T.TextureError as e:\n", "                except KeyError as e:\n"),
    "sub_off_modal_uncounted": ('                        sub["off_face_draws"] += 1\n',
                                '                        sub["off_face_draws"] += 0\n'),
    "arity_uncounted": ('                fd["arity_mismatch"] += 1\n', '                fd["arity_mismatch"] += 0\n'),
    # ---- S4: the writer's (THE GLB)
    "uv_without_half": ("                uv += T.uv_texcoord(k[0] | k[1] << 8, page_w=256, page_h=256)\n",
                        "                uv += (k[0] / 256.0, k[1] / 256.0)\n"),
    "v_flipped": ("                uv += T.uv_texcoord(k[0] | k[1] << 8, page_w=256, page_h=256)\n",
                  "                uv += (lambda s, t: (s, 1.0 - t))(*T.uv_texcoord(k[0] | k[1] << 8, page_w=256, "
                  "page_h=256))\n"),
    "colour_from_packets": (
        "    stored = {fi: stored_colours(cap.container, pl.families[fi]) for fi in fams_written}\n",
        "    stored = {fi: stored_colours(cap.container, pl.families[fi]) for fi in fams_written}\n"
        "    for _d in shown:\n"
        "        for _f, _p in _d.ties.items():\n"
        "            _lk = packet_look(cap.prims[_p][2])\n"
        "            if _lk is not None and len(_lk.colours) == len(stored[_d.family][_f]):\n"
        "                stored[_d.family][_f] = _lk.colours\n"),
    "grey_with_stored_colour": ("        if fl.grey:\n            return ()\n",
                                "        if fl.grey and False:\n            return ()\n"),
    "sampler_at_index_0": ("        si = len(samplers)\n", "        si = 0\n"),
    "cutout_blended": ('            mat["alphaMode"], mat["alphaCutoff"] = "MASK", 0.5\n',
                       '            mat["alphaMode"] = "BLEND"\n'),
    "collapsed_rule_off": ("            live = [r for r in recs if r[4]] or recs\n", "            live = recs\n"),
    # ---- S5: THE SIGHTINGS and THE FLAG RULE's count
    "sightings_off": ("                    got[b].add((di, d.family, k))\n                    break\n",
                      "                    break\n"),
    "early_sighting_unjudged": ('                    bp["early"].append((box, src, None if rgba is None else '
                                '_crop(rgba, box)))\n', "                    pass\n"),
    "flag_rule_uncounted": ("            flag += k not in d.ties and _flag_back(scr, fam.corners[k])\n",
                            "            flag += 0\n"),
    "flag_rule_tied_counted": ("            flag += k not in d.ties and _flag_back(scr, fam.corners[k])\n",
                               "            flag += _flag_back(scr, fam.corners[k])\n"),
    # S5's review: each clause of THE SIGHTINGS, THE FLAG RULE's view test, THE GAMMA CAST's untextured half, the
    # coverage and scope disclosures' second branches, every drawn class named
    "sight_binding_unchecked": ("                if lk is not None and lk.textured and lk.binding == b:\n",
                                "                if lk is not None and lk.textured:\n"),
    "sight_alias_rule_off": ('            if not hits or (not fam.faces[k].get("no_cull") and P._cross(corners) <= 0):\n',
                             "            if not hits:\n"),
    "sight_union_off": ("                if mks[mi][0] == b:\n                    got[b].add((di, fi, k))\n",
                        "                if False:\n                    got[b].add((di, fi, k))\n"),
    "flag_plane_off": ("    if max(xs) < 0 or min(xs) >= PLANE[0] or max(ys) < 0 or min(ys) >= PLANE[1]:\n"
                       "        return False\n", ""),
    "flag_behind_eye": ("    if all(p[2] <= 0 for p in pts):\n        return False\n", ""),
    "gamma_none_dropped": ('        return f["vram"] + f["none"]\n', '        return f["vram"]\n'),
    "disc14_unplaced_dropped": ("    if wp and (ide < wp or unplaced):", "    if wp and ide < wp:"),
    "disc15_multibone_off": ('    if ctx["multi_bone"]:\n', "    if False:\n"),
    "classes_sparse": ('                       "classes": dict({c: 0 for c in CLASS_NAMES}, **classes),',
                       '                       "classes": dict(classes),'),
    # ---- S8: THE FADE LAW
    "fade_mean": ("                pm_of[di] = fade_permille(median(r))\n",
                  "                pm_of[di] = fade_permille(sum(r) / len(r))\n"),
    "fade_dark_channels": ("for c in range(3) if s[c] >= FADE_MIN_CHANNEL]", "for c in range(3) if s[c] > 0]"),
    "fade_first_corner": ("    return [p[c] / s[c] for s, p in zip(stored, packet)",
                          "    return [p[c] / s[c] for s, p in zip(stored[:1], packet[:1])"),
    "fade_unclamped": ("    return max(0, min(FADE_MAX, int(round(1000.0 * k))))", "    return int(round(1000.0 * k))"),
    "fade_hold_resets": ("                    pm = held\n", "                    pm = FADE_ONE\n"),
    "fade_not_change_only": ("        if not out or pm != out[-1][1]:\n", "        if True:\n"),
    # S9: THE FOLD WEIGHT LAW
    "fold_tied_collapsed": ("        return tuple(0.0 if q in d.ties else 1.0 for q in self.quads)",
                            "        return tuple(1.0 if q in d.ties else 0.0 for q in self.quads)"),
    "fold_b_dropped": ('        return "B" if c2 <= -P.INFORMATIVE_CROSS else None', "        return None"),
    "fold_snapshot_unrefused": ("            if fam.exploded or any(tuple(pl.positions[r]) != base for r in recs_of[fk]):",
                                "            if fam.exploded:"),
    "fold_exploded_unrefused": ("            if fam.exploded or any(tuple(pl.positions[r]) != base for r in recs_of[fk]):",
                                "            if any(tuple(pl.positions[r]) != base for r in recs_of[fk]):"),
    "fold_twin_single_sided": ('            mat["doubleSided"] = True\n', '            mat["doubleSided"] = False\n'),
    "fade_inexact_ties_read": ("            if P.packet_corners(cap.prims[pi][2]) != corners:\n"
                               "                inexact.add((d.family, fi))\n",
                               "            if fade and P.packet_corners(cap.prims[pi][2]) != corners and "
                               "packet_look(cap.prims[pi][2]):\n"
                               "                pairs.append(((d.family, fi), stored[d.family][fi], "
                               "packet_look(cap.prims[pi][2]).colours))\n"
                               "            if P.packet_corners(cap.prims[pi][2]) != corners:\n"
                               "                inexact.add((d.family, fi))\n"),
}


def _check_route_blur(M):
    with pytest.MonkeyPatch.context() as mp:
        check_route(M, mp)


#: each mutant's check -- the same checks the tests above run on the real module
CHECKS = {
    "no_exact_filter": check_exact_tie_law, "own_abr_class": check_batching, "walk_state_ignored": check_walk_state,
    "textured_sets_walk": check_walk_state, "no_push_reset": check_push_and_frame_reset,
    "codec_255_31": check_reference_frame, "clut_row_shifted": check_packet_layout, "uv_swapped": check_packet_layout,
    "modal_first_draw": check_modal, "frame_last_draw": check_reference_frame, "stored_pool_shift": check_arity,
    "stored_flat_arity": check_arity, "sub_all_first": check_sub_after, "sub_never_first": check_sub_first,
    "color_ignored": check_settings_block, "raw_out_of_key": check_raw_key, "15bpp_decoded": check_15bpp_grey,
    "raw_with_no_look_material": check_view_transform, "blur_rule_dropped": _check_route_blur,
    "fallback_off": check_fallback, "alias_rule_off": check_alias, "frozen_never": check_frozen,
    "fallback_whole_row": check_fallback_own_window, "leftover_all_shown": check_leftover,
    "mesh_pool_unbounded": check_mesh_pool, "mesh_limits_dropped": check_vertex_limit,
    "ark_swap_dropped": check_ark_swap, "fire_multi_clamp_dropped": check_settings,
    "decode_error_uncaught": check_decode_error, "sub_off_modal_uncounted": check_sub_off_modal,
    "arity_uncounted": check_arity,
    "uv_without_half": check_glb, "v_flipped": check_glb, "colour_from_packets": check_glb_colours,
    "grey_with_stored_colour": check_grey_white, "sampler_at_index_0": lambda M: check_glb(M, creature=True),
    "cutout_blended": check_glb, "collapsed_rule_off": check_collapsed,
    "sightings_off": check_sightings, "early_sighting_unjudged": check_sightings,
    "flag_rule_uncounted": check_flag_rule, "flag_rule_tied_counted": check_flag_rule,
    "sight_binding_unchecked": check_sightings, "sight_alias_rule_off": check_sightings_alias,
    "sight_union_off": check_sightings_alias, "flag_plane_off": check_flag_rule, "flag_behind_eye": check_flag_rule,
    "gamma_none_dropped": check_view_transform, "disc14_unplaced_dropped": check_coverage,
    "disc15_multibone_off": check_scope, "classes_sparse": lambda M: check_classes(M),
    **{k: check_fade for k in ("fade_mean", "fade_dark_channels", "fade_first_corner", "fade_unclamped",
                               "fade_hold_resets", "fade_not_change_only", "fade_inexact_ties_read")},
    "fold_tied_collapsed": check_fold, "fold_b_dropped": check_fold_b_only,
    "fold_snapshot_unrefused": lambda M: check_fold_refused(M, "snapshot"),
    "fold_exploded_unrefused": lambda M: check_fold_refused(M, "exploded"),
    "fold_twin_single_sided": check_fold,
}


def check_classes(M):
    """``face_draws.classes`` names every drawn class, zeros included (the design's JSON)."""
    _pl, _trs, lp = _plan(_frozen_world()[1], mod=M)
    assert lp.block()["face_draws"]["classes"] == {"OPA": 36, "ADD63": 0, "ADD127": 0, "ADD31": 0, "SUB": 0}


def _mutant(tmp_path, kind):
    """A copy of ``look.py`` with one rule broken (:data:`MUTANTS`), loaded as a sibling module of the real one (its
    relative imports resolve) -> the module. ``of`` / ``table``: another module of the package and its mutants."""
    return _sibling(tmp_path, L, MUTANTS, kind, "look")


def _sibling(tmp_path, of, table, kind, tag):
    src = open(of.__file__, encoding="utf-8").read()
    old, new = table[kind]
    assert src.count(old) == 1, (kind, src.count(old))
    path = tmp_path / ("_%s_mutant_%s.py" % (tag, kind))
    path.write_text(src.replace(old, new), encoding="utf-8")
    name = "ff9mapkit.summons.view._%s_mutant_%s" % (tag, kind)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod                             # dataclasses resolve their module while it executes
    try:
        spec.loader.exec_module(mod)
    finally:
        del sys.modules[name]
    return mod


def test_the_sweep_names_a_check_for_every_mutant():
    assert set(CHECKS) == set(MUTANTS)


@pytest.mark.parametrize("kind", sorted(MUTANTS))
def test_each_look_mutant_is_caught(tmp_path, kind):
    CHECKS[kind](L)                                     # the check holds on the real module ...
    M = _mutant(tmp_path, kind)
    with pytest.raises(Exception):                      # ... and fails on the mutant (an AssertionError, or a crash)
        CHECKS[kind](M)


#: THE FIRST-KEY LAW's mutants: copies of props.py -> each caught by its check, which writes through the copy's own
#: ``attach``
PROPS_MUTANTS = {
    "first_key_off": ("            if verts[v][1] is None:                     # the first corner using v keys it in "
                      "place\n", "            if False:\n"),
    "first_key_slot_copied": ("                verts[v] = (v, k)\n                where[(v, k)] = w = v\n",
                              "                verts.append((v, k))\n                where[(v, k)] = w = len(verts) - 1\n"),
    # S5: THE DISCLOSURE SWAP
    "disclosure_not_swapped": ("        say = list(look.disclosures)\n",
                               "        say = [PLACEHOLDER_LINE] + list(look.disclosures)\n"),
    # S8: THE FADE LAW's runs keyed by the stamped node names
    "fade_names_unstamped": ('        block["look"] = look.block(names={t.name: by_base[t.name][0] for t in trs})\n',
                             '        block["look"] = look.block()\n'),
    # S9: THE FOLD -- the target moving nothing; the second triangle left on c3, the copy unused
    "fold_target_still": ("        delta[3 * c3c:3 * c3c + 3] = [vb[c1w][i] - vb[c3c][i] for i in range(3)]\n",
                          "        delta[3 * c3c:3 * c3c + 3] = [0.0, 0.0, 0.0]\n"),
    "fold_on_c3": ("            tris[key + FOLD_SUFFIX].append(wound((tw[1][0], tw[1][1], c3c)))\n",
                   "            tris[key + FOLD_SUFFIX].append(wound(tw[1]))\n"),
}
PROPS_CHECKS = {"first_key_off": lambda PM, tp: check_first_key(PM),
                "first_key_slot_copied": lambda PM, tp: check_first_key(PM),
                "disclosure_not_swapped": lambda PM, tp: check_swap(PM),
                "fade_names_unstamped": lambda PM, tp: check_fade_names(PM),
                "fold_target_still": lambda PM, tp: check_fold(L, PM), "fold_on_c3": lambda PM, tp: check_fold(L, PM)}


@pytest.mark.parametrize("kind", sorted(PROPS_MUTANTS))
def test_each_first_key_mutant_is_caught(tmp_path, kind):
    PROPS_CHECKS[kind](P, tmp_path)
    PM = _sibling(tmp_path, P, PROPS_MUTANTS, kind, "props")
    with pytest.raises(Exception):
        PROPS_CHECKS[kind](PM, tmp_path)
    if kind == "first_key_off":                         # ... and R5b's own bytes would move: the pool orphaned
        with pytest.raises(AssertionError):
            check_r5b_bytes(tmp_path, attach=PM.attach)


#: THE SIDECAR's mutants (R5c S5): copies of manifest.py with one rule broken -> each caught by its check
MANIFEST_MUTANTS = {
    "gamma_rule_unchecked": ('            if doc["view_transform"] != want:\n', "            if False:\n"),
    "look_unvalidated": ('        _check_look(p["look"])\n', "        pass\n"),
    "v2_counts_optional": ('                    bad("%s is missing %r (version %d)" % (sec, k, version))\n',
                           "                    pass\n"),
    "newer_says_re_export": ('        bad("version %d; this reader knows %s -- update the add-on" % (v, ", ".join(map('
                             'str, known))))\n', "        pass\n"),
    "v1_look_allowed": ('    if version == 1 and "look" in p:\n', "    if False:\n"),
    "routes_sum_unchecked": ('    if sum(r.values()) != lk["faces"]["15bpp"]:\n', "    if False:\n"),
    "image_name_unchecked": ('        if name != _IMAGE_NAME % (int(e["tpage"], 16), int(e["clut"], 16)):\n',
                             "        if False:\n"),
    # S5's review: THE GAMMA CAST's untextured half, and the sections' counts held against each other
    "gamma_none_dropped": ('            want = "Raw" if f["vram"] + f["none"] > 0 else "Standard"\n',
                           '            want = "Raw" if f["vram"] > 0 else "Standard"\n'),
    "colour_scale_unchecked": ('            and _num(s.get("color")) and s["color"] == _COLOR_DATA[s["col_intensity"]]\n',
                               '            and _num(s.get("color"))\n'),
    "threshold_unchecked": ('            and _num(s.get("threshold")) and s["threshold"] in _THRESHOLDS\n',
                            '            and _num(s.get("threshold"))\n'),
    "swaps_order_unchecked": ('            and all(b[0] > a[0] for a, b in zip(s["sub_swaps"], s["sub_swaps"][1:]))):\n',
                              "            ):\n"),
    "classes_sparse_allowed": ('("face_draws", "classes"): _CLASSES,', '("face_draws", "classes"): (),'),
    "unbound_subsets_unchecked": ('    if f["inexact_only"] + lk["guards"]["decode_error"] > f["unbound"]:\n',
                                  "    if False:\n"),
    "sub_faces_unchecked": ('    if so["faces"] > so["face_draws"] or (so["faces"] == 0) != (so["face_draws"] == 0):\n',
                            "    if False:\n"),
    "lacking_bindings_unchecked": ('    if la["bindings"] > la["packets"] or (la["bindings"] == 0) != '
                                   '(la["packets"] == 0):\n', "    if False:\n"),
    "route_words_repeat": (' or len(set(w.split("+"))) != len(w.split("+"))', ""),
    "images_unworn_unchecked": ('    if len(ims) > f["vram"] or bool(ims) != (f["vram"] > 0):\n', "    if False:\n"),
    "image_undrawn_allowed": ('                and e["face_draws"] >= 1 and 1 <= e["versions"]',
                              '                and 1 <= e["versions"]'),
    "class_names_unchecked": ('    if set(lk["face_draws"]["classes"]) - set(_CLASSES):\n', "    if False:\n"),
    # S8: THE FADE LAW's runs, change-only and keyed by a prop node
    "fade_change_only_unchecked": ("            if any(b[1] == a[1] for a, b in zip(runs, runs[1:])):\n",
                                   "            if False:\n"),
    "fade_nodes_unchecked": ("        if stray:\n", "        if False:\n"),
}
#: the S5 review's consistency mutants: each caught by :func:`check_consistency`
_CONSISTENCY_MUTANTS = ("colour_scale_unchecked", "threshold_unchecked", "swaps_order_unchecked",
                        "classes_sparse_allowed", "unbound_subsets_unchecked", "sub_faces_unchecked",
                        "lacking_bindings_unchecked", "route_words_repeat", "images_unworn_unchecked",
                        "image_undrawn_allowed")
MANIFEST_CHECKS = {"gamma_rule_unchecked": check_gamma, "look_unvalidated": check_look_refusals,
                   "v2_counts_optional": check_v2_counts, "newer_says_re_export": check_versions,
                   "v1_look_allowed": check_versions, "routes_sum_unchecked": check_look_refusals,
                   "image_name_unchecked": lambda MM: check_image_name(MM), "gamma_none_dropped": check_gamma,
                   "class_names_unchecked": check_look_refusals,
                   "fade_change_only_unchecked": check_fade_refusals, "fade_nodes_unchecked": check_fade_refusals,
                   **{k: (lambda MM: check_consistency(MM)) for k in _CONSISTENCY_MUTANTS}}


def check_image_name(MM):
    _lp, block, kw = _v2()
    b = json.loads(json.dumps(block))
    ims = b["look"]["images"]
    name = next(iter(ims))
    ims[name.replace("ff9_prop_page_", "ff9_prop_page_1")] = ims.pop(name)
    with pytest.raises(ValueError, match="not named for its binding"):
        _doc(b, kw, MM)


def test_the_manifest_sweep_names_a_check_for_every_mutant():
    assert set(MANIFEST_CHECKS) == set(MANIFEST_MUTANTS) and set(PROPS_CHECKS) == set(PROPS_MUTANTS)


@pytest.mark.parametrize("kind", sorted(MANIFEST_MUTANTS))
def test_each_manifest_mutant_is_caught(tmp_path, kind):
    MANIFEST_CHECKS[kind](MAN)
    MM = _sibling(tmp_path, MAN, MANIFEST_MUTANTS, kind, "manifest")
    with pytest.raises((Exception, pytest.fail.Exception)):     # an inner pytest.raises that did not raise is Failed
        MANIFEST_CHECKS[kind](MM)
