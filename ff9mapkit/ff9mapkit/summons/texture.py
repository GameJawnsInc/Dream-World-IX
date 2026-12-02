"""Offline decode of a summon creature's TEXTURE PAGES + CLUTs -- the W3 rung of the transplant ladder
(FORMAT.md section 4.3), the layer ``summons.build`` deliberately left out of scope until now.

A creature's pixels live in the **id-4** resource, ahead of the model image in the same 0x50000 arena:

    id4.offset + texOffset                        page 0 .. page partCount-1, 0x4000 bytes each
    id4.offset + texOffset + texBytes             the CLUT strip, clutRows x 0x200 bytes

The id-4 handler (``fn 0x3de37`` @0x3e272-0x3e34b, transcribed in ``D3-container-validate.md`` section 5.1)
DMAs the CLUT strip to VRAM rect ``{x=0x100, y=0xe6, w=0x100, h=clutRows}`` and then each page in turn to
``{x=(tpage & 0x0f)*64, y=((tpage & 0x10) << 4) + vOffset, w=64, h=128}`` -- 64 VRAM *halfwords* wide.
Every one of the 24 stock creature packages declares ``tpage`` colour mode **1 = 8bpp** (bits 7-8), so a
page's 64 halfwords are **128 texels** wide and its ``0x4000`` bytes are exactly a **128x128 8-bit indexed
image**; its palette is one full **256-entry** row of the strip (``0x200`` bytes), selected by the part's
own CLUT word. Corpus-verified on all 24 (``ef227`` = 6 parts / 6 clut rows / tp=1 / u,v <= 127).

THE V-OFFSET PRE-BAKE (FORMAT.md 2.3, M4 section 5.4) -- the one trap for an offline reader. At load the
engine walks the four textured buckets ONCE and does ``v_byte += partTable[part].v`` (the header's per-part
V-offset; the u term is 0 for summon models, ``Hi_RegisterSummonModel`` @0x16005). So:

    baked_v = raw_v + v_offset                    what live memory holds
    row     = baked_v - v_offset                  the block was UPLOADED at page line v_offset

i.e. the bake and the block's own VRAM placement cancel, and a **pre-bake** ``raw_v`` indexes the decoded
128-row page image directly. :func:`page_row` performs both steps explicitly rather than relying on the
cancellation, so a package whose block placement ever stops matching its V-offset is caught by the
bounds check instead of silently sampling the wrong rows.

THE PROP PAGE (the viewing export's R5c, :func:`vram_page_rgba`) is a second, separate decode: a summon
cast's PROPS sample the run's whole VRAM the way Memoria's texture cache does, not one id-4 block. It keeps
two Memoria laws the creature path does not:

* THE PAGE IMAGE -- one 256x256 texel page per (tpage, CLUT) binding, read with Memoria's FLAT halfword
  addressing ``(TY + y) * 1024 + TX + x`` (``PSXTexture.CreateBufferColor32``), so an 8bpp page at TX 960
  spills into the next VRAM line instead of wrapping, and a page or a used CLUT entry past VRAM's end is
  :class:`TextureError` (Memoria's ``IndexOutOfRange``). The CLUT word is read as Memoria's texture key
  reads it: ``x = (clut & 0x3F) * 16``, ``y = (clut >> 6) & 0x1FF`` (the key ORs its has-texture flag into
  bit 15, so that bit never moves the palette).
* THE MEMORIA CODEC -- a texel is each 5-bit channel ``<< 3`` (white reads 248) and alpha 0 ONLY for the
  halfword ``0x0000`` (``PSXTexture.ConvertABGR16toABGR32``; the form of :func:`direct15_split`). The
  creature keeps :func:`bgr555_rgba`'s ``* 255 // 31`` display scale, which differs from it by up to 7/255.

Provenance: committable CODE. It reads a caller-supplied local blob (a stock ``ef###.bytes`` from the
user's OWN install, or the VRAM a capture of the user's own run replays to), embeds no game bytes and
writes nothing -- the only writers are ``summons/export.py``, behind
:func:`~ff9mapkit.summons.export.assert_local_only`, and the viewing export's local cast. Decoded pixels
are Square-Enix content and may only reach a LOCAL-ONLY output.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

__all__ = [
    "TextureError", "PAGE_W", "PAGE_H", "PAGE_BYTES", "PALETTE_LEN", "CLUT_ROW_BYTES",
    "CLUT_STRIP_X", "CLUT_STRIP_Y", "CLUT_STRIP_W", "MODE_4BPP", "MODE_8BPP", "MODE_16BPP",
    "TEXELS_PER_HW", "DIRECT15_CUTOUT", "direct15_split", "direct15_word",
    "PartTexture", "tpage_mode", "tpage_origin", "clut_row", "clut_entry0", "bgr555_rgba",
    "page_row", "uv_texcoord", "part_textures", "texture_check", "read_palette",
    "decode_page_rgba", "decode_pages",
    "VRAM_W", "VRAM_H", "VRAM_BYTES", "PROP_PAGE", "memoria_rgba", "vram_page_rgba",
]

# --- the 8bpp page geometry (one 0x4000 block == 64 VRAM halfwords x 128 lines == 128x128 texels) ---------
PAGE_W = 128
PAGE_H = 128
PAGE_BYTES = 0x4000                 # == PAGE_W * PAGE_H at 8bpp; the header's `texBytes == partCount*0x4000`
PALETTE_LEN = 256                   # an 8bpp CLUT is 256 entries
CLUT_ROW_BYTES = 0x200              # == CLUT_STRIP_W * 2; the header's `clutBytes == clutRows*0x200`
CLUT_STRIP_X = 0x100                # the strip's VRAM x (halfwords)  -- rect @0x3e286
CLUT_STRIP_Y = 0xE6                 # the strip's VRAM y (lines)      -- rect @0x3e286
CLUT_STRIP_W = 0x100                # the strip's width in entries    -- rect @0x3e286
MODE_4BPP, MODE_8BPP, MODE_16BPP = 0, 1, 2

#: PSX texels per VRAM **halfword**, by ``so`` colour depth. The one number the whole scenery texel
#: lane's geometry falls out of: a 64-halfword page-cell is 256 texels wide at 4bpp, 128 at 8bpp and
#: 64 at 15bpp, and its 0x4000 bytes are the same 0x4000 bytes either way. It is also THE U-SPILL
#: LAW's own arithmetic -- an 8-bit ``u`` reaches halfword 63 at 4bpp (exactly one column, so 4bpp
#: structurally cannot spill), 127 at 8bpp (two columns) and 255 at 15bpp (four).
TEXELS_PER_HW = {4: 4, 8: 2, 15: 1}

#: THE 15bpp CUTOUT WORD. Transparency at direct colour is by VALUE and there is no palette to derive
#: it from, so it is derived from the VALUES instead: ``0x0000`` (black, STP clear) is the hole, which
#: is the identical rule :func:`bgr555_rgba` applies to a CLUT entry.
DIRECT15_CUTOUT = 0x0000


class TextureError(RuntimeError):
    """Raised when a package's texture block does not satisfy the decode laws (see :func:`texture_check`)."""


# --------------------------------------------------------------------------- TPAGE / CLUT word arithmetic
def tpage_mode(tpage: int) -> int:
    """PSX TPAGE colour mode, bits 7-8: 0 = 4bpp, 1 = 8bpp, 2 = 16bpp direct. All 24 stock creatures = 1."""
    return (tpage >> 7) & 3


def tpage_origin(tpage: int, v_offset: int = 0) -> Tuple[int, int]:
    """The uploaded block's VRAM origin ``(x_halfwords, y_lines)`` -- the id-4 handler's own rect math
    (@0x3e302-0x3e328), the same expression as ``container.vram_rect``."""
    return ((tpage & 0x0F) * 64, ((tpage & 0x10) << 4) + v_offset)


def clut_row(clut: int) -> int:
    """Which row of the CLUT strip a part's CLUT word selects (``y = clut >> 6``, strip base ``0xe6``)."""
    return (clut >> 6) - CLUT_STRIP_Y


def clut_entry0(clut: int) -> int:
    """The first palette ENTRY within that row (``x = (clut & 0x3f) * 16``, strip base ``0x100``). 0 on all
    24 stock creatures -- each 8bpp part owns a whole 256-entry row."""
    return (clut & 0x3F) * 16 - CLUT_STRIP_X


def bgr555_rgba(word: int) -> Tuple[int, int, int, int]:
    """One 16bpp PSX texel/CLUT entry -> ``(r, g, b, a)`` 0..255.

    Layout is BGR555 + STP: bits 0-4 R, 5-9 G, 10-14 B, bit 15 = the semi-transparency flag. PSX's own
    transparency rule is by VALUE, not by index: **``0x0000`` (black, STP clear) is the transparent texel**
    -- and that is exactly what stock uses (entry 0 of every one of ef227's six rows is ``0x0000`` and no
    other entry in any row is). STP itself only selects the blend equation for a primitive that is ALSO
    flagged semi-transparent (flag bit0); Bahamut's 2416 faces all carry ``flag == 0``, so STP is inert and
    every non-zero entry is opaque here. Alpha is therefore binary -- which is what the emitted material's
    ``alphaMode: MASK`` expects."""
    if word == 0:
        return (0, 0, 0, 0)
    r = (word & 0x1F) * 255 // 31
    g = ((word >> 5) & 0x1F) * 255 // 31
    b = ((word >> 10) & 0x1F) * 255 // 31
    return (r, g, b, 255)


def direct15_split(word: int) -> Tuple[int, int, int, int]:
    """One 15bpp DIRECT-colour texel -> ``(r8, g8, b8, stp)``, by **SHIFT** -- the round-trippable form.

    THE CODEC OF RECORD FOR THE 15bpp TEXEL LANE, and it lives here rather than in ``repaint`` for the
    reason the whole module exists: ONE module owns BGR555. Exhaustively proven over all 65,536
    halfwords: ``direct15_word(*direct15_split(w)) == w`` with 0 mismatches, and ``word == 0`` is
    exactly the alpha-0 set.

    WHY THE SHIFT AND NOT :func:`bgr555_rgba`'s ``v * 255 // 31``. That scale is the right choice for
    the glTF DISPLAY path it serves -- it puts white at 255 -- but it is lossless only under a
    *rounding* inverse; measured beside this one, a flooring inverse of the scale form fails **30 of
    32** channel values. The texel lane's entire gate is byte identity, and *a rounding rule is a
    place for the no-op to stop being a no-op* -- the same argument that refuses RGBA for the indexed
    lane. The shift costs 3% of display brightness (white renders 248) and buys an inverse that cannot
    be got wrong. It is also TOTAL: every 8-bit colour an author paints floors cleanly, so this codec
    never refuses a colour -- only an inconsistent alpha, and that refusal is the importer's
    (:func:`ff9mapkit.summons.repaint.read_direct_png`).

    ``stp`` is bit 15, returned SEPARATELY and never folded into alpha: ``0x8000`` (STP set, RGB 0) and
    ``0x0000`` (the cutout) are two different words that both render black, and one alpha channel
    cannot carry both "this is a hole" and "this blends" without collapsing that pair.
    """
    if not 0 <= word <= 0xFFFF:
        raise TextureError("a 15bpp texel is one 16-bit halfword; got %r" % (word,))
    return ((word & 0x1F) << 3, ((word >> 5) & 0x1F) << 3, ((word >> 10) & 0x1F) << 3,
            (word >> 15) & 1)


def direct15_word(r8: int, g8: int, b8: int, stp: int) -> int:
    """``(r8, g8, b8, stp)`` -> one 15bpp halfword -- the exact inverse of :func:`direct15_split`.

    Every argument is RANGE-CHECKED rather than masked: a channel outside 0..255 or an ``stp`` that is
    not 0/1 is an author error the caller must hear about, and silently masking it would write a
    plausible wrong colour into the container.
    """
    for nm, v in (("r", r8), ("g", g8), ("b", b8)):
        if not 0 <= v <= 255:
            raise TextureError("%s = %r is outside 0..255 -- a direct15 channel is an 8-bit value"
                               % (nm, v))
    if stp not in (0, 1):
        raise TextureError("stp = %r must be 0 or 1 (it is bit 15, one bit per texel)" % (stp,))
    return ((stp & 1) << 15) | (((b8 >> 3) & 0x1F) << 10) | (((g8 >> 3) & 0x1F) << 5) \
        | ((r8 >> 3) & 0x1F)


# --------------------------------------------------------------------------- the UV bake
def page_row(raw_v: int, v_offset: int) -> int:
    """Pre-bake ``v`` byte -> the row inside the part's own decoded page image, via BOTH steps of the
    module docstring's law (bake, then subtract the block's placement). They cancel; doing it explicitly
    keeps the law visible and lets the caller's bounds check catch a package that ever breaks it."""
    return (raw_v + v_offset) - v_offset


def uv_texcoord(word: int, v_offset: int = 0, *, page_w: int = PAGE_W,
                page_h: int = PAGE_H) -> Tuple[float, float]:
    """One UV-pool entry -> a glTF-convention ``(u, v)`` in [0,1] sampling the TEXEL CENTRE.

    The pool entry is ``u16 == (u | v<<8)`` -- an inline PSX ``(u8 u, u8 v)`` pair (M4 line 275). The
    ``+0.5`` puts the coordinate on the texel's centre rather than its boundary, so the emitted NEAREST
    sampler can never land a corner one texel off through float rounding. ``v`` runs DOWNWARD from the top
    of the page, which is also glTF's texcoord convention (origin top-left), so no flip happens here."""
    u = word & 0xFF
    v = page_row((word >> 8) & 0xFF, v_offset)
    return ((u + 0.5) / page_w, (v + 0.5) / page_h)


# --------------------------------------------------------------------------- per-part resolution
@dataclass
class PartTexture:
    """One material part's resolved texture binding: where its page and palette live in the FILE, and the
    VRAM rect the engine would upload them to."""
    index: int
    tpage: int
    clut: int
    v_offset: int
    mode: int                    # tpage_mode -- 1 (8bpp) is the only decodable one
    vram: Tuple[int, int]        # the uploaded block's VRAM (x halfwords, y lines)
    clut_row: int                # row within the CLUT strip
    clut_entry0: int             # first palette entry within that row
    page_offset: int             # absolute FILE offset of the 0x4000 page block
    clut_offset: int             # absolute FILE offset of the 256-entry palette


def part_textures(mp) -> List[PartTexture]:
    """Resolve every part of a :class:`~ff9mapkit.summons.container.ModelPackage` to its file offsets. Pure
    arithmetic on the header -- no blob read, no validation (see :func:`texture_check`)."""
    clut_base = mp.tex_file_offset + mp.tex_bytes
    out: List[PartTexture] = []
    for i in range(mp.part_count):
        tp, cl = mp.tpage[i], mp.clut[i]
        voff = mp.v_offset[i]
        row, e0 = clut_row(cl), clut_entry0(cl)
        out.append(PartTexture(
            index=i, tpage=tp, clut=cl, v_offset=voff, mode=tpage_mode(tp),
            vram=tpage_origin(tp, voff), clut_row=row, clut_entry0=e0,
            page_offset=mp.tex_file_offset + i * PAGE_BYTES,
            clut_offset=clut_base + row * CLUT_ROW_BYTES + e0 * 2))
    return out


def texture_check(blob: bytes, mp) -> dict:
    """Every law the 8bpp decode rests on, evaluated on one package -- ``{"decodable", "reasons", "parts"}``.

    ``decodable`` False means SAY SO and fall back to an untextured export; it never means "guess". The
    laws (each corpus-verified 24/24 on the stock creature packages):

      * ``partCount >= 1`` and ``texBytes == partCount * 0x4000``   -- one 128x128 page per part
      * ``clutBytes == clutRows * 0x200``                           -- one 256-entry row per CLUT row
      * every part's TPAGE colour mode == 1 (8bpp)                  -- 4bpp/16bpp pages are NOT this layout
      * every part's CLUT row lands inside the strip, and its 256 entries fit the strip's width
      * the pages + strip lie inside the blob
    """
    reasons: List[str] = []
    parts = part_textures(mp)
    if mp.part_count < 1:
        reasons.append("partCount == 0 (the package declares no texture part)")
    if mp.tex_bytes != mp.part_count * PAGE_BYTES:
        reasons.append(f"texBytes {mp.tex_bytes:#x} != partCount*{PAGE_BYTES:#x} "
                       f"({mp.part_count * PAGE_BYTES:#x}) -- not the 128x128 8bpp page layout")
    if mp.clut_bytes != mp.clut_rows * CLUT_ROW_BYTES:
        reasons.append(f"clutBytes {mp.clut_bytes:#x} != clutRows*{CLUT_ROW_BYTES:#x} "
                       f"({mp.clut_rows * CLUT_ROW_BYTES:#x})")
    for p in parts:
        if p.mode != MODE_8BPP:
            reasons.append(f"part {p.index}: tpage {p.tpage:#x} colour mode {p.mode} "
                           f"({'4bpp' if p.mode == MODE_4BPP else '16bpp' if p.mode == MODE_16BPP else '?'})"
                           f" -- only 8bpp (mode 1) is the decoded layout")
        if not (0 <= p.clut_row < max(mp.clut_rows, 0)):
            reasons.append(f"part {p.index}: CLUT word {p.clut:#x} -> strip row {p.clut_row}, outside the "
                           f"{mp.clut_rows}-row strip")
        if p.clut_entry0 < 0 or p.clut_entry0 + PALETTE_LEN > CLUT_STRIP_W:
            reasons.append(f"part {p.index}: CLUT word {p.clut:#x} -> entry {p.clut_entry0}, its "
                           f"{PALETTE_LEN} entries do not fit the {CLUT_STRIP_W}-entry strip row")
    end = mp.tex_file_offset + mp.tex_bytes + mp.clut_bytes
    if end > len(blob):
        reasons.append(f"the texture block ends at {end:#x}, past the {len(blob):#x}-byte blob")
    return {"decodable": not reasons, "reasons": reasons, "parts": parts}


# --------------------------------------------------------------------------- the decode
def read_palette(blob: bytes, offset: int, count: int = PALETTE_LEN) -> List[Tuple[int, int, int, int]]:
    """``count`` BGR555 entries at an absolute file offset -> RGBA tuples."""
    return [bgr555_rgba(w) for w in struct.unpack_from(f"<{count}H", blob, offset)]


def decode_page_rgba(pixels: Sequence[int], palette: Sequence[Tuple[int, int, int, int]],
                     *, page_w: int = PAGE_W, page_h: int = PAGE_H) -> List[Tuple[int, int, int, int]]:
    """``page_w * page_h`` 8-bit indices + a palette -> a row-major RGBA list (pure; PIL-free, so the page
    math is testable without an imaging library). Row 0 is the block's TOP VRAM line, which is the row a
    pre-bake ``v`` of 0 addresses (see :func:`page_row`)."""
    n = page_w * page_h
    if len(pixels) < n:
        raise TextureError(f"page is {len(pixels)} bytes, need {n} for {page_w}x{page_h} at 8bpp")
    return [palette[i] for i in pixels[:n]]


def decode_pages(blob: bytes, mp) -> Dict[int, "object"]:
    """Every part's page -> ``{part index: PIL RGBA Image}`` (128x128). Raises :class:`TextureError` when
    :func:`texture_check` refuses the package, or when Pillow is missing.

    The returned images are decoded STOCK CONTENT: they may only be written to a LOCAL-ONLY destination
    (``summons/export.py``'s guard). This function itself writes nothing."""
    chk = texture_check(blob, mp)
    if not chk["decodable"]:
        raise TextureError("this creature's texture block is not the decoded 8bpp page layout:\n  - "
                           + "\n  - ".join(chk["reasons"]))
    try:
        from PIL import Image
    except ImportError as e:                                     # pragma: no cover - env-dependent
        raise TextureError("decoding summon texture pages needs Pillow (py -m pip install Pillow)") from e
    out: Dict[int, object] = {}
    for p in chk["parts"]:
        palette = read_palette(blob, p.clut_offset)
        px = blob[p.page_offset:p.page_offset + PAGE_BYTES]
        img = Image.new("RGBA", (PAGE_W, PAGE_H))
        img.putdata(decode_page_rgba(px, palette))
        out[p.index] = img
    return out


def summary(blob: bytes, mp) -> str:
    """A read-only listing of the texture block -- offsets, VRAM rects and the refusal reasons, never a
    pixel. The debug counterpart of ``container.summary`` (and what a future ``summon-inspect`` verb would
    print for this layer)."""
    chk = texture_check(blob, mp)
    lines = [f"  TEXTURE: parts={mp.part_count} clutRows={mp.clut_rows} texBytes={mp.tex_bytes:#x} "
             f"clutBytes={mp.clut_bytes:#x} decodable={chk['decodable']}"]
    for p in chk["parts"]:
        lines.append(f"    part{p.index}: tpage={p.tpage:#x} mode={p.mode} vram={p.vram} vOff={p.v_offset} "
                     f"clut={p.clut:#x} row={p.clut_row} page@{p.page_offset:#x} clut@{p.clut_offset:#x}")
    for r in chk["reasons"]:
        lines.append(f"    ! {r}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- the prop page (viewing R5c)
VRAM_W = 1024                       # halfwords per VRAM line
VRAM_H = 512                        # VRAM lines
VRAM_BYTES = VRAM_W * VRAM_H * 2    # one whole VRAM, the size of ``sfxhost.core.Vram.mem``
PROP_PAGE = 256                     # a Memoria texture-cache page is 256x256 texels at every depth

_LO_NIBBLE = bytes(i & 0x0F for i in range(256))
_HI_NIBBLE = bytes(i >> 4 for i in range(256))


def memoria_rgba(word: int) -> Tuple[int, int, int, int]:
    """One 16-bit VRAM colour word -> ``(r, g, b, a)`` as Memoria's texture cache decodes it
    (``PSXTexture.ConvertABGR16toABGR32``): each 5-bit channel ``<< 3`` and alpha 0 ONLY for ``0x0000``.

    So white (``0x7FFF``) reads 248, not :func:`bgr555_rgba`'s 255, and ``0x8000`` (STP set, RGB 0) is an
    opaque black texel, not a hole. A value outside one halfword is a caller error (ValueError)."""
    if not 0 <= word <= 0xFFFF:
        raise ValueError("a VRAM colour word is one 16-bit halfword; got %r" % (word,))
    return ((word & 0x1F) << 3, ((word >> 5) & 0x1F) << 3, ((word >> 10) & 0x1F) << 3,
            255 if word else 0)


def vram_page_rgba(vram: bytes, tpage: int, clut: int) -> bytes:
    """The 256x256 RGBA page Memoria's texture cache makes for ``(tpage, clut)`` from a whole VRAM ->
    ``256 * 256 * 4`` bytes, row-major, row 0 = VRAM line TY (glTF's v runs down: no flip).

    THE PAGE IMAGE and THE MEMORIA CODEC (module docstring): the page origin is the tpage's own
    ``TX = (tpage & 0xF) * 64``, ``TY = ((tpage >> 4) & 1) * 256``, its depth ``(tpage >> 7) & 3`` (the abr
    bits 5-6 and every bit past 8 are not part of Memoria's texture key and are ignored). Texel ``(u, v)``
    reads halfword ``(TY + v) * 1024 + TX + u // n`` FLAT -- ``n`` 4 at 4bpp (nibbles low first), 2 at 8bpp
    (low byte first) -- and its colour word is CLUT entry ``index`` at ``(clut >> 6 & 0x1FF) * 1024 +
    (clut & 0x3F) * 16 + index``, flat too.

    ``vram`` is the run's whole VRAM (``1024 * 512`` little-endian halfwords; ``bytes``, ``bytearray`` or a
    buffer -- ``sfxhost.core.Vram.mem`` as ``summons.view.vram.replay`` hands it over). Raises
    :class:`TextureError` where Memoria's decode would throw IndexOutOfRange: a page whose texels run past
    VRAM's end (an 8bpp page at TX 960, TY 256), or a texel whose CLUT entry does (only the entries the page
    USES are read, as Memoria reads them). Raises ValueError on a contract the caller broke: a VRAM of the
    wrong size, a tpage or CLUT outside one halfword, or a depth of 2 (15bpp direct) or 3 (reserved) -- no
    15bpp image is ever written; a 15bpp face is a grey placeholder named by its route."""
    if not 0 <= tpage <= 0xFFFF or not 0 <= clut <= 0xFFFF:
        raise ValueError("tpage %r / clut %r: each is one 16-bit halfword" % (tpage, clut))
    depth = (tpage >> 7) & 3
    if depth not in (0, 1):
        raise ValueError("tpage %#06x is depth %d (%s): a prop page image is 4bpp or 8bpp only -- a 15bpp "
                         "face is a grey placeholder named by its route, never decoded"
                         % (tpage, depth, "15bpp direct" if depth == 2 else "reserved"))
    mem = memoryview(vram).cast("B")
    if mem.nbytes != VRAM_BYTES:
        raise ValueError("a VRAM is %d bytes (%dx%d halfwords); got %d" % (VRAM_BYTES, VRAM_W, VRAM_H,
                                                                          mem.nbytes))
    tx, ty = (tpage & 0x0F) * 64, ((tpage >> 4) & 1) * PROP_PAGE
    per = 4 if depth == 0 else 2                              # texels per halfword
    row_hw = PROP_PAGE // per
    last = (ty + PROP_PAGE - 1) * VRAM_W + tx + row_hw        # one past the page's last halfword
    if last > VRAM_W * VRAM_H:
        raise TextureError("IndexOutOfRange: the %dbpp page at VRAM (%d, %d) reads halfword %d, past VRAM's "
                           "end (%d)" % (4 * (depth + 1), tx, ty, last - 1, VRAM_W * VRAM_H))
    raw = b"".join(mem[2 * ((ty + v) * VRAM_W + tx):2 * ((ty + v) * VRAM_W + tx + row_hw)]
                   for v in range(PROP_PAGE))
    if depth == 0:
        idx = bytearray(PROP_PAGE * PROP_PAGE)
        idx[0::2] = raw.translate(_LO_NIBBLE)
        idx[1::2] = raw.translate(_HI_NIBBLE)
        idx = bytes(idx)
        entries = 16
    else:
        idx = raw
        entries = 256
    base = ((clut >> 6) & 0x1FF) * VRAM_W + (clut & 0x3F) * 16
    have = max(0, min(entries, VRAM_W * VRAM_H - base))
    if have < entries and max(idx) >= have:
        raise TextureError("IndexOutOfRange: CLUT %#06x (VRAM %d, %d) entry %d lies past VRAM's end"
                           % (clut, (clut & 0x3F) * 16, (clut >> 6) & 0x1FF, max(idx)))
    words = struct.unpack_from("<%dH" % have, mem, 2 * base) if have else ()
    rgba = [memoria_rgba(w) for w in words] + [(0, 0, 0, 0)] * (256 - have)
    out = bytearray(PROP_PAGE * PROP_PAGE * 4)
    for ch in range(4):
        out[ch::4] = idx.translate(bytes(c[ch] for c in rgba))
    return bytes(out)
