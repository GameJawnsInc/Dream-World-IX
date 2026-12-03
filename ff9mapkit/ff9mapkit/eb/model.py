"""Structured, byte-exact model of a FF9 field event script (``.eb``).

An :class:`EbScript` is a *parsed view* over the raw bytes. The raw bytes are always the
source of truth: parsing only derives structure for queries and locators, and every edit
(in :mod:`ff9mapkit.eb.edit`) splices the existing bytes rather than re-serializing from the
parse. So ``EbScript.from_bytes(x).to_bytes() == x`` holds for any valid input — the round
trip is the identity. (Verified across every shipped/room ``.eb`` in the Phase-1 tests.)

File layout (little-endian), reverse-engineered + confirmed against Memoria's EventEngine
and the project's existing tooling:

    [0x00] 'EV'                      magic
    [0x02] u8  container version     2 in every stock binary (9753 of 9753, all groups and languages).
                                     0 or 1 is still read as this layout: no real file says so, but many
                                     hand-built test fixtures do (Layout.version_note)
    [0x03] u8  entryCount            number of entry-table slots
    [0x04..0x2B]                     header (opaque; preserved verbatim)
    [0x2C..0x7F]  84 bytes           PSX field-name string (FF9 text encoding; per-language,
                                     cosmetic/debug — the field is resolved by DictionaryPatch
                                     + filename, not by this string)
    [0x80]  entry table              entryCount * 8 bytes, each:
                                       off:u16  (entry start, RELATIVE to 0x80)
                                       sz :u16  (entry byte length; 0 = empty slot)
                                       loc:u8   flags:u8   pad:u16
    entry body (when sz > 0):
        type:u8  funcCount:u8
        funcCount * (tag:u16, fpos:u16)          func table; fpos RELATIVE to entryStart+2
        ... bytecode ...
      => a function's code starts at  entryStart + 2 + fpos  and runs to the next func's
         start (or the entry end). This "funcBasePos = entryStart + 2" convention is the one
         subtlety that trips up naive parsers. "Next" means next in ADDRESS order, never past the
         entry's end: kit-built tables are not monotonic and can park an fpos past the end (see
         :meth:`EbScript._parse_entry`).

THE SECOND CONTAINER (version 3). Memoria v2026.11.09 reads a second layout, written by Hades Workshop
0.52 and later (its "Steam mod" export). It is told apart by byte 2 alone (``studies/eb-container/PLAN.md``
has the engine and tool source it was read from, and what was measured):

    [0x00] 'EV'
    [0x02] u8  3
    [0x03] u8  mode                  0 = a whole script; non-zero = an APPEND file, a patch the engine
                                     merges into the field's whole script entry by entry
    [0x04] u8  entryCount
    [0x05..0x80]  124 bytes          the same header + name block -- ONLY when mode == 0
    entry table (at 0x81, or at 0x05 in an append file): entryCount * 17 bytes, each:
        memoria_id:i32               0-999 = an entry of the stock script (by its stock index),
                                     1000+ = an entry a mod added
        player_link:i32              the playable character this entry is (negative = none)
        append_mode:u8               bit 0 = this row carries a body (replace / add when merged);
                                     bit 1 = the engine starts the entry itself after Main_Init
        off:u16  sz:u16  loc:u8  flags:u8  pad:u16      as the stock row, but ``off`` counts from the
                                     END of the table, not from its start
    entry bodies: unchanged.

:class:`EbScript` REFUSES that layout by name unless the caller passes ``memoria=True``: every editor
(:mod:`ff9mapkit.eb.edit`) and several scanners index the STOCK table by hand, so a version-3 file read
as stock is misread, and one spliced as stock is destroyed. The readers that can prove their reading
(``eb-src``, ``disasm``) opt in.
"""

from __future__ import annotations

from dataclasses import dataclass

import struct

from ..binutils import u16
from . import disasm

MAGIC = b"EV"
ENTRY_TABLE_OFF = 0x80          # 128
ENTRY_SLOT_SIZE = 8
NAME_OFF = 0x2C                 # 44
NAME_LEN = 84
HEADER_LEN = ENTRY_TABLE_OFF    # everything before the entry table (header + name)

VERSION_STOCK = 2               # EventEngineUtils.FORMAT_EB_VERSION_VANILLA
VERSION_MEMORIA = 3             # Hades Workshop SCRIPT_VERSION_PENTRY: what its mod export writes
MEMORIA_SLOT_SIZE = 17          # i32 memoria_id + i32 player_link + u8 append_mode + the stock 8
NAME_BLOCK_LEN = 124            # header + name, [0x04..0x80) in a stock file
APPEND_INCLUDE = 1              # append_mode bit 0: the row carries a body
APPEND_AUTOSTART = 2            # append_mode bit 1: started by the engine after Main_Init
NO_PLAYER_LINK = -1             # how a stock entry linked to no character reads (CharacterId.NONE)
BEATRIX = 11                    # the last stock entry's link (ObjTable.ReadData)
STOCK_PLAYER_ENTRIES = 9        # the last nine stock entries are the playable characters


class EbLayoutError(ValueError):
    """The bytes are an ``.eb``, but not in a container layout this reader was asked to read."""


@dataclass(frozen=True)
class Layout:
    """Where one ``.eb`` container keeps its parts. Derived from the first five bytes alone, the way
    ``EventEngineUtils.ReadEventDataHeader`` derives it."""

    version: int               # header byte 2
    mode: int                  # 0 in a stock file; a version-3 file's mode byte (non-zero = append file)
    entry_count: int
    name_off: "int | None"     # start of the 124-byte header + name block; None in an append file
    table_off: int             # first byte of the entry table
    slot_size: int             # 8 stock, 17 version 3

    @property
    def stock(self) -> bool:
        """The stock LAYOUT: byte 2 of 2, which every stock binary says -- or below 2, which only
        hand-built fixtures say (see :meth:`version_note`)."""
        return self.version <= VERSION_STOCK

    def version_note(self) -> str:
        """Why a stock-layout file whose byte 2 is not 2 is a fixture and not a script: empty otherwise.
        The kit has always read such a file as stock, and the engine before v2026.11.09 never looked at
        the byte. Memoria v2026.11.09 does: it reads the stock 8-byte rows only when the byte is exactly
        2 (``ObjTable.ReadData(..., version == FORMAT_EB_VERSION_VANILLA)``)."""
        if self.version >= VERSION_STOCK:
            return ""
        return (f"header byte 2 is {self.version}, not 2: Memoria v2026.11.09 would read this file's entry "
                f"rows as 17-byte ones and not load it (every stock binary says 2)")

    @property
    def table_end(self) -> int:
        return self.table_off + self.entry_count * self.slot_size

    @property
    def body_base(self) -> int:
        """What an entry's ``off`` counts from: the table's START in a stock file, its END in version 3."""
        return self.table_off if self.stock else self.table_end

    def slot_off(self, i: int) -> int:
        return self.table_off + i * self.slot_size

    def describe(self) -> str:
        if self.stock:
            return "the stock container layout" + ("" if self.version == VERSION_STOCK
                                                   else f" (byte 2 = {self.version})")
        kind = ("a whole script" if self.mode == 0
                else f"an append file, mode {self.mode}: a patch merged into the field's whole script, no name block")
        return (f"Memoria's version-{self.version} container layout ({kind}; {self.slot_size}-byte entry rows "
                f"carrying memoria_id, player link and append_mode; offsets counted from the table's end)")


def read_layout(data: bytes) -> Layout:
    """The container layout of ``data``. Raises ``ValueError`` when it is not an ``.eb`` at all and
    :class:`EbLayoutError` when byte 2 is a version nothing writes. Reading the layout is not reading
    the file: :class:`EbScript` still refuses a version-3 file unless asked for it."""
    data = bytes(data[:5])
    if data[:2] != MAGIC:
        raise ValueError(f"not an .eb script (magic={data[:2]!r}, expected {MAGIC!r})")
    version = data[2]                     # (a header cut short raises IndexError here, as it always did)
    if version <= VERSION_STOCK:          # 2: every stock binary. 0, 1: hand-built fixtures (Layout.version_note)
        return Layout(version, 0, data[3], 4, ENTRY_TABLE_OFF, ENTRY_SLOT_SIZE)
    if version == VERSION_MEMORIA:
        mode = data[3]
        if mode == 0:
            return Layout(version, 0, data[4], 5, 5 + NAME_BLOCK_LEN, MEMORIA_SLOT_SIZE)
        return Layout(version, mode, data[4], None, 5, MEMORIA_SLOT_SIZE)
    raise EbLayoutError(
        f"header byte 2 is {version}: not a container version this kit knows (2 = the stock layout, every "
        f"stock binary; 3 = Memoria's, written by Hades Workshop 0.52+). Memoria v2026.11.09 would read it "
        f"as version 3, but nothing writes it and a later version may not keep that layout.")


def require_stock_layout(data: bytes, what: str = "this tool") -> None:
    """Refuse, by name, bytes that are not in the stock container layout. THE guard for every reader and
    editor that indexes the stock entry table by hand (``ENTRY_TABLE_OFF + i * 8``)."""
    lay = read_layout(data)
    if not lay.stock:
        raise EbLayoutError(
            f"this .eb is in {lay.describe()} -- read by Memoria v2026.11.09+, written by Hades Workshop "
            f"0.52+. {what[:1].upper() + what[1:]} works on the stock layout (version 2) only and would misread "
            f"it. `ff9mapkit eb-src` and `ff9mapkit disasm` read it.")


def pack_entry(entry_type: int, funcs) -> bytes:
    """Serialize ONE entry from ``[(tag, body), ...]``: ``<type:u8><funcCount:u8>``, the func table
    (``<tag:u16><fpos:u16>`` per func, ``fpos`` relative to entryStart+2 = the table's own start), then the
    bodies concatenated in table order -- the exact inverse of the per-entry parse in
    :meth:`EbScript.from_bytes`. THE one owner of this layout: the content injectors reach it through
    :func:`ff9mapkit.content.region.pack_entry_funcs`; the ten inlined copies it replaced had drifted to
    four docstrings each citing a different sibling as "the reference". Raises ``ValueError`` when the
    bodies push a func's ``fpos`` past u16 (the engine could never find that func) -- the guard only the
    ``ebsrc`` copy used to carry; the others raised a raw ``struct.error`` there."""
    table = b""
    pos = len(funcs) * 4
    for tag, body in funcs:
        if pos > 0xFFFF:
            raise ValueError(f"func table overflows u16 fpos at tag {tag}")
        table += struct.pack("<HH", tag, pos)
        pos += len(body)
    return bytes([entry_type, len(funcs)]) + table + b"".join(b for _, b in funcs)


@dataclass(frozen=True)
class Func:
    """One function within an entry."""

    index: int
    tag: int
    fpos: int          # relative to entryStart + 2
    abs_start: int     # absolute byte offset of this function's code
    abs_end: int       # where it ends: the next body in address order, clamped to the entry end (>= abs_start)

    @property
    def length(self) -> int:
        return self.abs_end - self.abs_start


@dataclass(frozen=True)
class Entry:
    """One entry-table slot and (if non-empty) its parsed body."""

    index: int
    off: int           # relative to 0x80 (version 3: to the END of the entry table)
    size: int
    loc: int
    flags: int
    abs_start: int     # 0x80 + off (version 3: table end + off)
    abs_end: int       # abs_start + size
    type: int | None
    func_count: int
    funcs: tuple[Func, ...]
    # What the engine's ObjTable holds for this row. A version-3 file stores them; a stock file has no
    # such bytes and the engine derives them from the row's place (ObjTable.ReadData, vanillaFormat).
    memoria_id: int = 0        # stock: the row's own index
    player_link: int = NO_PLAYER_LINK   # the CharacterId this entry is; negative = none
    append_mode: int = 0       # APPEND_INCLUDE | APPEND_AUTOSTART; 0 in a stock file

    @property
    def empty(self) -> bool:
        return self.size == 0

    @property
    def included(self) -> bool:
        """Does this row carry a body the engine takes when it merges an append file?"""
        return bool(self.append_mode & APPEND_INCLUDE)

    @property
    def autostart(self) -> bool:
        """Does the engine start this entry itself, after Main_Init (EBin.ProceedAutoStartEntries)?"""
        return bool(self.append_mode & APPEND_AUTOSTART)

    def func_by_tag(self, tag: int) -> Func | None:
        for f in self.funcs:
            if f.tag == tag:
                return f
        return None


class EbScript:
    """Parsed, byte-exact view of a ``.eb`` field script."""

    def __init__(self, data: bytes, *, memoria: bool = False):
        """``memoria=True`` also reads Memoria's version-3 container. Leave it off unless every use of the
        result goes through :attr:`layout` / :class:`Entry` offsets: anything that indexes the stock table
        by hand misreads such a file, which is why the default refuses it by name."""
        self.data = bytes(data)
        if self.data[:2] != MAGIC:
            raise ValueError(f"not an .eb script (magic={self.data[:2]!r}, expected {MAGIC!r})")
        if not memoria:
            require_stock_layout(self.data)
        self.layout = read_layout(self.data)
        if len(self.data) < self.layout.table_end and not self.layout.stock:
            raise ValueError(f"truncated .eb: its {self.layout.entry_count}-row entry table ends at byte "
                             f"{self.layout.table_end}, the file is {len(self.data)} bytes")
        self.entry_count = self.layout.entry_count
        self.entries: tuple[Entry, ...] = tuple(self._parse_entry(i) for i in range(self.entry_count))

    # -- construction / serialization --
    @classmethod
    def from_bytes(cls, data: bytes, *, memoria: bool = False) -> "EbScript":
        return cls(data, memoria=memoria)

    @classmethod
    def from_file(cls, path, *, memoria: bool = False) -> "EbScript":
        with open(path, "rb") as fh:
            return cls(fh.read(), memoria=memoria)

    def to_bytes(self) -> bytes:
        return self.data

    # -- the container --
    @property
    def version(self) -> int:
        """Header byte 2: 2 = the stock layout, 3 = Memoria's."""
        return self.layout.version

    @property
    def mode(self) -> int:
        """A version-3 file's mode byte: 0 = a whole script, non-zero = an append file. 0 for stock."""
        return self.layout.mode

    @property
    def is_append_file(self) -> bool:
        """A patch the engine merges into the field's whole script -- never a script by itself."""
        return self.layout.mode != 0

    # -- parsing --
    def _slot_off(self, i: int) -> int:
        return self.layout.slot_off(i)

    def _stock_player_link(self, i: int) -> int:
        """The link the engine gives a STOCK row by its place (``ObjTable.ReadData``, vanillaFormat): the
        last entry is Beatrix, the eight before it are characters 0-7, the rest are linked to no one."""
        n = self.entry_count
        if i + 1 >= n:
            return BEATRIX
        if i + STOCK_PLAYER_ENTRIES >= n:
            return i + STOCK_PLAYER_ENTRIES - n
        return NO_PLAYER_LINK

    def _parse_entry(self, i: int) -> Entry:
        d = self.data
        so = self._slot_off(i)
        if self.layout.stock:
            ids = (i, self._stock_player_link(i), 0)
        else:
            ids = (int.from_bytes(d[so:so + 4], "little", signed=True),
                   int.from_bytes(d[so + 4:so + 8], "little", signed=True), d[so + 8])
            so += MEMORIA_SLOT_SIZE - ENTRY_SLOT_SIZE          # the stock 8 bytes follow the 9 new ones
        off = u16(d, so)
        size = u16(d, so + 2)
        loc = d[so + 4]
        flags = d[so + 5]
        abs_start = self.layout.body_base + off
        abs_end = abs_start + size
        if size == 0:
            return Entry(i, off, size, loc, flags, abs_start, abs_end, None, 0, (), *ids)
        etype = d[abs_start]
        fc = d[abs_start + 1]
        fbase = abs_start + 2
        raw_funcs = []
        q = fbase
        for _ in range(fc):
            tag = u16(d, q)
            fpos = u16(d, q + 2)
            raw_funcs.append((tag, fpos))
            q += 4
        # A function ends where the NEXT BODY starts -- the next in (fpos, table index) order, a tie going to
        # the later-listed one (a zero-length alias falls through into it: 1534 stock world functions) --
        # and never past its entry's end. Every stock table is monotonic, so this is the next-listed fpos
        # there. A kit-built one is not: the blank's Main_Loop (tag 1) is parked past the entry's end, and
        # after add_reinit the table reads tag 0, tag 1, tag 10. Bounded by the next-LISTED fpos,
        # Main_Init ran over Main_Reinit and 65 bytes beyond the entry, and replace_function_body deleted
        # them. A function starting at/past the end is empty (``abs_end == abs_start``).
        order = sorted(range(fc), key=lambda k: (raw_funcs[k][1], k))
        nxt = {a: fbase + raw_funcs[b][1] for a, b in zip(order, order[1:])}
        funcs = []
        for fi, (tag, fpos) in enumerate(raw_funcs):
            fstart = fbase + fpos
            fend = max(fstart, min(nxt.get(fi, abs_end), abs_end))
            funcs.append(Func(fi, tag, fpos, fstart, fend))
        return Entry(i, off, size, loc, flags, abs_start, abs_end, etype, fc, tuple(funcs), *ids)

    # -- convenient accessors --
    @property
    def name_block(self) -> bytes:
        """The 124-byte header + name block, verbatim; empty in an append file, which has none."""
        lo = self.layout.name_off
        return b"" if lo is None else self.data[lo:lo + NAME_BLOCK_LEN]

    @property
    def name_region(self) -> bytes:
        """The 84-byte PSX field-name field (per-language; preserved across edits). Empty in a
        version-3 append file."""
        return self.name_block[NAME_OFF - 4:NAME_OFF - 4 + NAME_LEN]

    @property
    def main(self) -> Entry:
        """Entry 0 — the Main entry (Main_Init = its first function, tag 0)."""
        return self.entries[0]

    def entry(self, i: int) -> Entry:
        return self.entries[i]

    def free_slots(self) -> list[int]:
        """Indices of empty entry-table slots, in order."""
        return [e.index for e in self.entries if e.empty]

    def first_free_slot(self) -> int:
        """Index of the first empty entry-table slot. When the table is FULL, returns
        :attr:`entry_count` (the index one past the last slot) -- the signal for
        :func:`ff9mapkit.eb.edit.append_entry` to grow the table. Real fields run to ~30 entries, so a
        content-dense field (e.g. an Ice Cavern screen with 6 jumps) legitimately needs more than the
        blank template's 10 slots; growth is on-demand so fields that fit stay byte-identical."""
        for e in self.entries:
            if e.empty:
                return e.index
        return self.entry_count

    def instrs(self, func: Func):
        """Iterate decoded instructions of a function."""
        yield from disasm.iter_code(self.data, func.abs_start, func.abs_end)

    def __repr__(self) -> str:
        used = sum(1 for e in self.entries if not e.empty)
        ver = "" if self.layout.stock else f" v{self.version} mode={self.mode}"
        return f"<EbScript {len(self.data)}B entries={self.entry_count} used={used}{ver}>"
