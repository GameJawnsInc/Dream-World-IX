"""The two `.eb` containers: the stock layout (version 2) and Memoria's version 3.

Memoria v2026.11.09 reads a second container layout, which Hades Workshop 0.52+ writes. The kit must
never read such a file as if it were stock (every editor indexes the stock entry table by hand), and
the two readers that opt in (`eb-src`, `disasm`) must read it exactly.

The version-3 files here are built by :func:`hw_write_steam`, a line-for-line port of the WRITER
(Hades Workshop `ScriptDataStruct::WriteSteam`), not by the kit's own assembler: so "the kit reads
back what was written" and "eb-src round-trips it" are checked against an independent construction.
That the ENGINE's loader reads these same bytes the same way is `studies/eb-container/engine_oracle.py`
(it needs a built Assembly-CSharp.dll, so it is a study script, not a test). Zero Square-Enix bytes.
"""
import argparse
import struct

import pytest

from ff9mapkit.eb import edit
from ff9mapkit.eb.ebsrc import EbSrcError, assemble_against, assemble_source, write_source
from ff9mapkit.eb.model import (APPEND_AUTOSTART, APPEND_INCLUDE, EbLayoutError, EbScript, pack_entry,
                                read_layout, require_stock_layout)

RET = b"\x04"
NAME = bytes(range(1, 125))                  # a 124-byte header + name block no two bytes of which agree


def _window(txid: int) -> bytes:
    return bytes([0x1F, 0x00, 0, 0]) + struct.pack("<H", txid)       # WindowSync(u8, u8, txid u16)


def row(body: bytes = b"", *, mid: int = 0, link: int = -1, append: int = 0, loc: int = 0, flag: int = 0):
    """One script entry as Hades Workshop holds it: the body plus the per-row values."""
    return {"body": body, "memoria_id": mid, "player_link": link, "append_mode": append,
            "loc": loc, "flag": flag}


def hw_write_steam(entries, *, mode: int = 0, name_block: bytes = NAME, latest: bool = True) -> bytes:
    """Port of Hades Workshop `ScriptDataStruct::WriteSteam(f, uselatestversion, lang)`
    (Source/Scripts.cpp; the same text in its "Version 0.52" commit 7bd2478 and at f428246).
    ``latest=False`` is the stock layout it still writes into the game's own archives.

    Statement for statement: magic, version, [file append_mode], entry count, the 124-byte block only
    when not (latest and append_mode != 0); then one row per entry -- memoria_id (int32), player_link
    (int32), append_mode (byte) when latest; offset + size, or 0 + 0 for a row an append file leaves
    out; allocate_amount, flag, a zero short -- and the bodies, placed from the END of the table when
    latest (from its start, after 8 bytes per row, otherwise)."""
    out = bytearray(b"EV")
    out.append(3 if latest else 2)
    if latest:
        out.append(mode)
    out.append(len(entries))
    if not latest or mode == 0:
        assert len(name_block) == 124
        out += name_block
    entry_pos = len(out)
    entry_offset = 0 if latest else 8 * len(entries)
    offsets = []
    for e in entries:
        offsets.append(entry_offset)
        if latest:
            out += struct.pack("<iiB", e["memoria_id"], e["player_link"], e["append_mode"])
        if latest and mode != 0 and (e["append_mode"] & 1) == 0:
            out += struct.pack("<HH", 0, 0)
        else:
            out += struct.pack("<HH", entry_offset, len(e["body"]))
            entry_offset += len(e["body"])
        out += bytes([e["loc"], e["flag"]]) + b"\x00\x00"
    if latest:
        entry_pos = len(out)
    for i, e in enumerate(entries):
        if latest and mode != 0 and (e["append_mode"] & 1) == 0:
            continue
        if e["body"]:
            at = entry_pos + offsets[i]
            out[at:at + len(e["body"])] = e["body"]       # HWSSeek(entry_pos, offsets[i]) then the bytes
    return bytes(out)


MAIN = pack_entry(0, [(0, _window(500) + RET), (1, RET)])
NPC = pack_entry(2, [(0, RET), (3, _window(501) + RET)])
NEW = pack_entry(1, [(0, _window(777) + RET)])


def whole_rows():
    """A whole script: main, an empty slot, an object, a character entry, a trailing empty."""
    return [row(MAIN, mid=0, loc=4), row(mid=1), row(NPC, mid=2, loc=3, flag=1),
            row(NPC, mid=3, link=0), row(mid=4, link=11)]


def append_rows():
    """An append file: replace entry 2, name entries 0 and 7 without a body, add an auto-started one."""
    return [row(MAIN, mid=0, loc=4),                                           # named only: bit 0 clear
            row(NPC, mid=2, loc=3, flag=1, append=APPEND_INCLUDE),            # replaces base entry 2
            row(mid=7, link=5),                                                # named only, no body at all
            row(NEW, mid=1000, append=APPEND_INCLUDE | APPEND_AUTOSTART)]     # a new entry, auto-started


def v3_whole() -> bytes:
    return hw_write_steam(whole_rows())


def v3_append() -> bytes:
    return hw_write_steam(append_rows(), mode=1)


def stock() -> bytes:
    return hw_write_steam(whole_rows(), latest=False)


def more_files() -> dict:
    """More shapes, each one a thing the engine's merge treats differently (the engine oracle runs them
    all; here they must round-trip). ``twelve`` is a stock whole script for the patches to land on."""
    body = pack_entry(0, [(0, RET)])
    inc, auto = APPEND_INCLUDE, APPEND_AUTOSTART
    return {
        "twelve": hw_write_steam([row(body + bytes([i]), loc=i) for i in range(12)], latest=False),
        "patch1": hw_write_steam([row(NEW, mid=3, append=inc, loc=9, flag=2, link=4),
                                  row(MAIN, mid=1000, append=inc | auto)], mode=1),
        "patch2": hw_write_steam([
            row(NPC, mid=3, append=inc, loc=1),          # replaces what patch1 replaced
            row(NPC, mid=1000, append=inc),              # a second "1000": ADDED again, never merged
            row(mid=11, link=11),                        # names the whole script's last entry
            row(MAIN, mid=4, link=2),                    # held by the tool, but bit 0 is clear: named only
            row(MAIN, mid=2000),                         # not a stock id and not included: unreachable
            row(NEW, mid=-5, append=inc)], mode=7),      # a negative id, included: a new entry
        # a whole script whose ids are not the row index, with append bits the engine throws away
        "permuted": hw_write_steam([row(MAIN, mid=5, loc=1), row(NPC, mid=0, link=3, append=3),
                                    row(mid=2, append=1), row(NEW, mid=1500, link=200)]),
        "hit0": hw_write_steam([row(NEW, mid=0, append=inc, loc=7)], mode=1),
        "no_body": hw_write_steam([row(MAIN, mid=0), row(mid=3)], mode=2),
    }


# --------------------------------------------------------------------- the layouts, from 5 bytes

def test_layout_is_read_from_the_header_the_way_the_engine_reads_it():
    """EventEngineUtils.ReadEventDataHeader: count at byte 3, or (version > 2) mode at 3 and count at 4;
    the 124-byte block is skipped only when mode == 0."""
    s, w, a = read_layout(stock()), read_layout(v3_whole()), read_layout(v3_append())
    assert (s.version, s.mode, s.entry_count, s.name_off, s.table_off, s.slot_size) == (2, 0, 5, 4, 128, 8)
    assert (w.version, w.mode, w.entry_count, w.name_off, w.table_off, w.slot_size) == (3, 0, 5, 5, 129, 17)
    assert (a.version, a.mode, a.entry_count, a.name_off, a.table_off, a.slot_size) == (3, 1, 4, None, 5, 17)
    # offsets count from the table's START in a stock file, from its END in version 3
    assert s.body_base == 128 and w.body_base == 129 + 5 * 17 and a.body_base == 5 + 4 * 17


@pytest.mark.parametrize("version", [4, 7, 255])
def test_a_version_nothing_writes_is_refused_by_name(version):
    data = bytearray(stock())
    data[2] = version
    with pytest.raises(EbLayoutError, match=f"header byte 2 is {version}"):
        read_layout(bytes(data))
    with pytest.raises(EbLayoutError, match="not a container version"):
        EbScript.from_bytes(bytes(data), memoria=True)
    with pytest.raises(EbSrcError, match="not a container version"):
        write_source(bytes(data))


@pytest.mark.parametrize("version", [0, 1])
def test_a_fixture_that_says_less_than_2_is_still_the_stock_layout_and_says_so(version):
    """No real file has byte 2 below 2, but some thirty test modules build stock-layout fixtures that
    leave it 0. The kit has always read those as stock and still does. What it now also knows: Memoria
    v2026.11.09 would not (it reads 8-byte rows only when the byte is exactly 2), and eb-src says so."""
    data = bytearray(stock())
    data[2] = version
    data = bytes(data)
    lay = read_layout(data)
    assert lay.stock and lay.version == version
    assert "would read this file's entry rows as 17-byte" in lay.version_note()
    assert read_layout(stock()).version_note() == "" and read_layout(v3_whole()).version_note() == ""
    assert ([e.size for e in EbScript.from_bytes(data).entries]
            == [e.size for e in EbScript.from_bytes(stock()).entries])
    src = write_source(data)
    line = next(ln for ln in src.splitlines() if ln.startswith(".byte2"))
    assert line.startswith(f".byte2 {version}  # header byte 2 is {version}, not 2")
    assert assemble_source(src) == data
    assert assemble_source(write_source(data, enrich=False)) == data


# --------------------------------------------------------------------- the refusal

@pytest.mark.parametrize("build", [v3_whole, v3_append])
def test_the_default_reader_refuses_version_3_by_name(build):
    """Before this, byte 2 was an opaque value: a version-3 file parsed as if it were stock, with the
    entry table read out of the name block."""
    with pytest.raises(EbLayoutError) as ex:
        EbScript.from_bytes(build())
    msg = str(ex.value)
    assert "version-3 container" in msg and "Hades Workshop" in msg and "eb-src" in msg
    assert isinstance(ex.value, ValueError)              # every "not an .eb I can use" handler still catches it


def test_the_stock_layout_still_reads_without_asking():
    eb = EbScript.from_bytes(stock())
    assert eb.version == 2 and eb.mode == 0 and not eb.is_append_file and eb.layout.stock
    assert [e.size for e in eb.entries] == [len(MAIN), 0, len(NPC), len(NPC), 0]
    require_stock_layout(stock())                        # and the guard is silent on it


@pytest.mark.parametrize("call", [
    lambda d: edit.insert_bytes(d, 300, b"\x04"),
    lambda d: edit.append_entry(d, 1, MAIN),
    lambda d: edit.grow_entry_table(d, 12),
    lambda d: edit.insert_entry_at(d, 1, MAIN),
    lambda d: edit.add_function(d, 0, 9, RET),
    lambda d: edit.remove_function(d, 0, 1),
    lambda d: edit.replace_function_body(d, 0, 0, RET),
    lambda d: edit.insert_in_function(d, 0, 0, 0, RET),
    lambda d: edit.remove_in_function(d, 0, 0, 0, 1),
    lambda d: edit.nop_range(d, 300, 1),
    lambda d: edit.patch_bytes(d, 300, b"\x04"),
    lambda d: edit.activate_block(d, RET),
    lambda d: edit.nop_cinematics(d),
])
def test_every_editor_refuses_a_version_3_file(call):
    """The editors index the stock table by hand. On a version-3 file that arithmetic lands in the
    name block, so the edit would be written into the wrong bytes: refuse instead, whole or append."""
    for data in (v3_whole(), v3_append()):
        with pytest.raises(EbLayoutError, match="stock layout"):
            call(data)


@pytest.mark.parametrize("call", [
    lambda eb: edit.insert_bytes(eb, 300, b"\x04"),
    lambda eb: edit.append_entry(eb, 1, MAIN),
    lambda eb: edit.replace_function_body(eb, 0, 0, RET),
])
def test_an_opted_in_parse_does_not_launder_a_version_3_file_into_an_editor(call):
    """The editors also take an EbScript. One read with ``memoria=True`` is still not theirs to splice."""
    with pytest.raises(EbLayoutError, match="stock layout"):
        call(EbScript.from_bytes(v3_whole(), memoria=True))


def test_the_logic_map_and_lint_refuse_a_version_3_file():
    from ff9mapkit import eblint, logic_map
    with pytest.raises(EbLayoutError):
        logic_map.build_logic_map(v3_whole())
    issues = eblint.lint_eb(v3_whole())                  # lint reports, it never raises
    assert [i.severity for i in issues] == ["error"]
    assert "version-3 container" in issues[0].message and "malformed" not in issues[0].message


# --------------------------------------------------------------------- the reading

def test_a_whole_version_3_script_reads_back_what_was_written():
    rows = whole_rows()
    eb = EbScript.from_bytes(v3_whole(), memoria=True)
    assert (eb.version, eb.mode, eb.entry_count, eb.is_append_file) == (3, 0, 5, False)
    assert eb.name_block == NAME and eb.name_region == NAME[40:]
    for e, r in zip(eb.entries, rows):
        assert eb.data[e.abs_start:e.abs_end] == r["body"]
        assert (e.memoria_id, e.player_link, e.append_mode, e.loc, e.flags) == (
            r["memoria_id"], r["player_link"], r["append_mode"], r["loc"], r["flag"])
    assert eb.entries[0].abs_start == eb.layout.table_end        # offset 0 = the first byte after the table
    assert [f.tag for f in eb.entries[2].funcs] == [0, 3]


def test_an_append_file_reads_back_what_was_written():
    rows = append_rows()
    eb = EbScript.from_bytes(v3_append(), memoria=True)
    assert (eb.version, eb.mode, eb.entry_count, eb.is_append_file) == (3, 1, 4, True)
    assert eb.name_block == b"" and eb.name_region == b""        # an append file has no name block
    assert [e.included for e in eb.entries] == [False, True, False, True]
    assert [e.autostart for e in eb.entries] == [False, False, False, True]
    assert [e.memoria_id for e in eb.entries] == [0, 2, 7, 1000]
    assert [e.player_link for e in eb.entries] == [-1, -1, 5, -1]
    # a row the file leaves out keeps its loc/flags but has no body: the writer stores 0, 0
    assert [(e.off, e.size) for e in eb.entries] == [(0, 0), (0, len(NPC)), (0, 0), (len(NPC), len(NEW))]
    assert (eb.entries[0].loc, eb.entries[0].empty) == (rows[0]["loc"], True)
    assert eb.data[eb.entries[1].abs_start:eb.entries[1].abs_end] == NPC
    assert eb.data[eb.entries[3].abs_start:eb.entries[3].abs_end] == NEW


def test_the_same_entries_decode_the_same_in_either_container():
    """The container changes where an entry is, never what is in it."""
    s = EbScript.from_bytes(stock())
    w = EbScript.from_bytes(v3_whole(), memoria=True)
    for a, b in zip(s.entries, w.entries):
        assert (a.type, a.func_count, a.size) == (b.type, b.func_count, b.size)
        for fa, fb in zip(a.funcs, b.funcs):
            assert (fa.tag, fa.fpos, fa.length) == (fb.tag, fb.fpos, fb.length)
            assert ([(i.op, i.args, i.length) for i in s.instrs(fa)]
                    == [(i.op, i.args, i.length) for i in w.instrs(fb)])
            assert fb.abs_start - fa.abs_start == w.entries[0].abs_start - s.entries[0].abs_start


def test_a_stock_row_gets_the_values_the_engine_derives_for_it():
    """ObjTable.ReadData(vanillaFormat): memoria_id is the row's index, the last row is Beatrix (11),
    the eight before it are characters 0-7, every other row is linked to no one; append_mode is 0."""
    body = pack_entry(0, [(0, RET)])
    eb = EbScript.from_bytes(hw_write_steam([row(body) for _ in range(12)], latest=False))
    assert [e.memoria_id for e in eb.entries] == list(range(12))
    assert [e.player_link for e in eb.entries] == [-1, -1, -1, 0, 1, 2, 3, 4, 5, 6, 7, 11]
    assert {e.append_mode for e in eb.entries} == {0}
    short = EbScript.from_bytes(hw_write_steam([row(body) for _ in range(3)], latest=False))
    assert [e.player_link for e in short.entries] == [6, 7, 11]   # fewer than nine rows: the tail of the band


def test_a_truncated_version_3_table_is_a_clean_error():
    with pytest.raises(ValueError, match="truncated"):
        EbScript.from_bytes(v3_append()[:20], memoria=True)


# --------------------------------------------------------------------- eb-src: the round trip

@pytest.mark.parametrize("build", [v3_whole, v3_append])
@pytest.mark.parametrize("enrich", [True, False])
def test_eb_src_round_trips_version_3_byte_for_byte(build, enrich):
    data = build()
    src = write_source(data, enrich=enrich)              # self-verifies internally
    assert assemble_source(src) == data
    assert write_source(assemble_source(src), enrich=enrich) == src


def test_the_source_of_a_version_3_file_says_what_it_is():
    whole, app = write_source(v3_whole(), enrich=False), write_source(v3_append(), enrich=False)
    assert ".container 3 mode=0" in whole and ".name " in whole
    assert ".container 3 mode=1" in app and ".name" not in app
    assert ".byte2" not in whole + app
    # what Hades Workshop's writer lays out IS the derived layout: no off= and no .gap
    assert "off=" not in whole + app and ".gap" not in whole + app
    assert ".entry 0 type=0 loc=4 flags=0 id=0 link=-1 append=0" in whole
    assert ".entry 3 type=2 loc=0 flags=0 id=3 link=0 append=0" in whole
    assert ".entry 4 EMPTY id=4 link=11 append=0" in whole
    assert ".entry 0 EMPTY loc=4 id=0 link=-1 append=0" in app          # named only: its loc survives
    assert ".entry 1 type=2 loc=3 flags=1 id=2 link=-1 append=1" in app
    assert ".entry 3 type=1 loc=0 flags=0 id=1000 link=-1 append=3" in app


def test_the_stock_source_form_is_unchanged():
    src = write_source(stock(), enrich=False)
    assert ".container" not in src and ".byte2" not in src
    assert "id=" not in src and "link=" not in src and "append=" not in src
    assert assemble_source(src) == stock()


def test_the_comments_say_what_the_engine_does_with_each_row():
    src = write_source(v3_append())
    lines = {ln.split()[1]: ln for ln in src.splitlines() if ln.startswith(".entry")}
    assert "names the whole script's entry with id 0; carries no body" in lines["0"]
    assert "replaces the whole script's entry with id 2" in lines["1"]
    assert "playable character: Quina" in lines["2"]
    assert "added as a new entry" in lines["3"] and "started by the engine after Main_Init" in lines["3"]
    assert "APPEND file" in next(ln for ln in src.splitlines() if ln.startswith(".container"))
    assert "not derived for a version-3 container" in src.splitlines()[0]
    assert assemble_source(src) == v3_append()           # and comments never reach the assembler


def _relaid(data: bytes, mutate) -> bytes:
    b = bytearray(data)
    mutate(b)
    return bytes(b)


def test_a_version_3_layout_the_writer_would_not_produce_still_round_trips():
    """No file Hades Workshop wrote was available, so its layout rules are read from its source. A file
    that differs -- bodies out of order, a left-out row with a stale offset, slack bytes, a pad word --
    must still come back byte for byte, with the difference spelled out in the source."""
    lay = read_layout(v3_whole())
    base, t = lay.body_base, lay.table_off

    def swap_bodies(b):                                  # entry 0's body last, entry 2's first, a 3-byte hole
        del b[base:]
        b += NPC + NPC + b"\xAA\xBB\xCC" + MAIN
        struct.pack_into("<HH", b, t + 0 * 17 + 9, 2 * len(NPC) + 3, len(MAIN))
        struct.pack_into("<HH", b, t + 2 * 17 + 9, 0, len(NPC))
        struct.pack_into("<HH", b, t + 3 * 17 + 9, len(NPC), len(NPC))
        struct.pack_into("<H", b, t + 1 * 17 + 9, 0)
        struct.pack_into("<H", b, t + 4 * 17 + 9, 9)     # a trailing empty parked somewhere of its own
        struct.pack_into("<H", b, t + 2 * 17 + 15, 0x1234)                  # a pad word
    odd = _relaid(v3_whole(), swap_bodies)
    src = write_source(odd, enrich=False)
    assert "off=" in src and ".gap off=" in src and "pad=4660" in src
    assert assemble_source(src) == odd

    def stale_offset(b):                                 # a left-out row of an append file that is not 0, 0
        struct.pack_into("<H", b, 5 + 0 * 17 + 9, 33)
        b += b"\x00\x00"                                 # and EOF slack
    odd2 = _relaid(v3_append(), stale_offset)
    src2 = write_source(odd2, enrich=False)
    assert ".entry 0 EMPTY loc=4 off=33 id=0" in src2 and ".gap" in src2
    assert assemble_source(src2) == odd2


def test_an_append_file_with_no_body_at_all_round_trips():
    """Every row left out: legal to the engine (the file then only names base entries)."""
    data = hw_write_steam([row(MAIN, mid=0), row(NPC, mid=3, link=2)], mode=2)
    assert len(data) == 5 + 2 * 17
    assert assemble_source(write_source(data, enrich=False)) == data


@pytest.mark.parametrize("name", sorted(more_files()))
def test_every_shape_the_engine_oracle_runs_round_trips(name):
    data = more_files()[name]
    for enrich in (True, False):
        src = write_source(data, enrich=enrich)
        assert assemble_source(src) == data
        assert "off=" not in src and ".gap" not in src   # all written by the writer port: the derived layout


def test_three_hundred_random_version_3_files_read_back_and_round_trip():
    """Seeded, so a failure reproduces. Every combination the hand-made files do not reach: any mode,
    any id (negative, stock, added), any link, any append byte (unknown bits too), empty and non-empty
    bodies in any order of rows -- first as the writer lays them out (the source must then need no
    off= and no .gap), then with a left-out row's offset disturbed and slack added at the end."""
    import random
    rng = random.Random(20261203)
    bodies = [b"", b"", MAIN, NPC, NEW]
    for n in range(300):
        mode = rng.choice([0, 0, 1, 1, 5, 255])
        rows = [row(rng.choice(bodies), mid=rng.choice([-7, 0, 1, 2, 63, 999, 1000, 1001, 70000]),
                    link=rng.choice([-1, -1, -2, 0, 5, 11, 200]),
                    append=rng.choice([0, 1, 2, 3, 3, 0x81, 0xFE]),
                    loc=rng.randrange(256), flag=rng.randrange(256))
                for _ in range(rng.randrange(0, 13))]
        if not rows:
            rows = [row(MAIN)]
        data = hw_write_steam(rows, mode=mode)
        eb = EbScript.from_bytes(data, memoria=True)
        assert (eb.version, eb.mode, eb.entry_count) == (3, mode, len(rows)), n
        for e, r in zip(eb.entries, rows):
            kept = not (mode and not r["append_mode"] & 1)          # an append file leaves the others out
            assert eb.data[e.abs_start:e.abs_end] == (r["body"] if kept else b""), n
            assert (e.memoria_id, e.player_link, e.append_mode, e.loc, e.flags) == (
                r["memoria_id"], r["player_link"], r["append_mode"], r["loc"], r["flag"]), n
        src = write_source(data, enrich=False)
        assert "off=" not in src and ".gap" not in src, n
        assert assemble_source(src) == data, n
        assert assemble_source(write_source(data)) == data, n       # and with the comments on

        odd = bytearray(data) + bytes(rng.randrange(0, 4))          # slack after the last body
        lay = eb.layout
        for e in eb.entries:
            if e.empty and rng.random() < 0.5:                      # an empty row parked somewhere of its own
                struct.pack_into("<H", odd, lay.slot_off(e.index) + 9, rng.randrange(0, 500))
        odd = bytes(odd)
        assert assemble_source(write_source(odd, enrich=False)) == odd, n


def test_the_engines_own_loader_reads_these_files_as_the_kit_does():
    """THE proof the reading rests on, when an engine is installed: `studies/eb-container/engine_oracle.py`
    runs the installed Assembly-CSharp.dll's `EventEngineUtils.SetupEventData` (no game is launched) on
    these files, alone and merged, and compares the engine, its ported loader and the kit's reader.
    Skips without the repo's study, a Windows PowerShell, or an install on Memoria v2026.11.09+."""
    import subprocess
    import sys
    from pathlib import Path

    from ff9mapkit import config
    script = Path(__file__).resolve().parents[2] / "studies" / "eb-container" / "engine_oracle.py"
    if sys.platform != "win32" or not script.is_file():
        pytest.skip("needs Windows PowerShell and the repo's studies/eb-container")
    try:
        managed = config.find_game_path(None) / "x64" / "FF9_Data" / "Managed"
    except config.ConfigError:
        pytest.skip("needs the FF9 install")
    if not (managed / "Assembly-CSharp.dll").is_file():
        pytest.skip(f"no Assembly-CSharp.dll under {managed}")
    r = subprocess.run([sys.executable, str(script), "--managed", str(managed)],
                       capture_output=True, text=True, timeout=600)
    out = r.stdout + r.stderr
    if r.returncode == 2:
        pytest.skip(f"the installed engine could not run the loader (not Memoria v2026.11.09+?): {out[-300:]}")
    assert r.returncode == 0, out[-3000:]
    agree = [ln for ln in out.splitlines() if "cases agree" in ln]
    assert agree and int(agree[0].split()[0]) >= 11, out[-1000:]      # loud: never green on no cases


# --------------------------------------------------------------------- eb-src: the grammar's edges

def _v3_src() -> str:
    return write_source(v3_whole(), enrich=False)


@pytest.mark.parametrize("mutate,msg", [
    (lambda s: s.replace(".container 3 mode=0", ".container 4 mode=0"), "only container this directive"),
    (lambda s: s.replace(".container 3 mode=0", ".container 2 mode=0"), "no .container line"),
    (lambda s: s.replace(".container 3 mode=0", ".container 3"), "takes a version and mode=M"),
    (lambda s: s.replace(".container 3 mode=0", ".container 3 mode=300"), "out of u8 range"),
    (lambda s: s.replace(".container 3 mode=0", ".container 3 mode=0\n.container 3 mode=0"), "duplicate .container"),
    (lambda s: s.replace(".container 3 mode=0", ".container 3 mode=1"), "has no name block"),
    (lambda s: s.replace(" id=0 ", " "), r"needs id="),
    (lambda s: s.replace(" append=0", "", 1), r"needs append="),
    (lambda s: s.replace(" link=-1", " link=4294967296", 1), "out of i32 range"),
    (lambda s: s.replace(" append=0", " append=256", 1), "out of u8 range"),
    (lambda s: s.replace(".entry 1 EMPTY", ".entry 1 EMPTY type=1"), "takes only off= loc= flags= pad= id= link= append="),
])
def test_a_malformed_version_3_source_is_a_named_error(mutate, msg):
    src = _v3_src()
    mutated = mutate(src)
    assert mutated != src, "the mutation did not apply -- the test would pass on nothing"
    with pytest.raises(EbSrcError, match=msg):
        assemble_source(mutated)


def test_container_must_come_before_the_name_and_the_entries():
    lines = _v3_src().splitlines()
    c = next(ln for ln in lines if ln.startswith(".container"))
    rest = [ln for ln in lines if ln != c]
    after_name = rest[:2] + [c] + rest[2:]               # .ebs, .name, then the directive
    assert after_name[1].startswith(".name")
    with pytest.raises(EbSrcError, match="must come before"):
        assemble_source("\n".join(after_name) + "\n")
    # after the entries, the first row is read as a stock one: its ids are what is refused
    with pytest.raises(EbSrcError, match="only a version-3 container"):
        assemble_source("\n".join(rest + [c]) + "\n")


@pytest.mark.parametrize("mutate,msg", [
    (lambda s: s.replace("flags=0", "flags=0 id=3 link=-1 append=0", 1), "only a version-3 container"),
    (lambda s: s.replace(".entry 1 EMPTY", ".entry 1 EMPTY id=1 link=-1 append=0"), "version-3 container stores"),
    (lambda s: s.replace(".entry 1 EMPTY", ".entry 1 EMPTY loc=2"), "only an off= override"),
])
def test_a_stock_source_takes_no_version_3_attribute(mutate, msg):
    src = write_source(stock(), enrich=False)
    mutated = mutate(src)
    assert mutated != src
    with pytest.raises(EbSrcError, match=msg):
        assemble_source(mutated)


def test_a_source_says_byte2_or_container_never_both():
    with pytest.raises(EbSrcError, match="container in a source that says .byte2"):
        assemble_source(_v3_src().replace(".ebs 1", ".ebs 1\n.byte2 0"))
    with pytest.raises(EbSrcError, match="byte2 in a source that declares its container"):
        assemble_source(_v3_src().replace(".container 3 mode=0", ".container 3 mode=0\n.byte2 0"))


@pytest.mark.parametrize("value", [3, 7, 9, 255])
def test_byte2_cannot_name_another_container(value):
    """`.byte2 N` used to carry header byte 2 through untouched, so `.byte2 3` minted a file that says
    "version 3" over stock rows: one the engine reads as garbage. It is the container version."""
    src = write_source(stock(), enrich=False).replace(".ebs 1", f".ebs 1\n.byte2 {value}")
    with pytest.raises(EbSrcError, match=r"container version.*\.container 3 mode=M"):
        assemble_source(src)


def test_byte2_2_is_still_read_as_the_stock_layout():
    src = write_source(stock(), enrich=False).replace(".ebs 1", ".ebs 1\n.byte2 2")
    assert assemble_source(src) == stock()


# --------------------------------------------------------------------- --against, and the CLI

def test_against_refuses_a_version_3_donor_by_name():
    with pytest.raises(EbSrcError, match="version-3 container layout") as ex:
        assemble_against(_v3_src(), v3_whole())
    assert "drop --against" in str(ex.value)


def test_against_refuses_a_source_in_another_container_than_its_donor():
    with pytest.raises(EbSrcError, match="the container is version 3 mode 0 here and version 2 mode 0") as ex:
        assemble_against(_v3_src(), stock())
    assert "drop --against" in str(ex.value)


def _ns(**kw):
    kw.setdefault("plain", False)
    return argparse.Namespace(**kw)


@pytest.mark.parametrize("build", [v3_whole, v3_append])
def test_cli_eb_src_and_eb_asm_round_trip_a_version_3_file(build, tmp_path, capsys):
    from ff9mapkit.cli import _cmd_eb_asm, _cmd_eb_src
    eb_path, src_path, out_path = tmp_path / "x.eb.bytes", tmp_path / "x.ebs", tmp_path / "out.eb"
    eb_path.write_bytes(build())
    assert _cmd_eb_src(_ns(target=str(eb_path), lang="us", out=str(src_path), verify_all=False)) == 0
    assert _cmd_eb_asm(_ns(src=str(src_path), out=str(out_path), verify_against=str(eb_path))) == 0
    assert out_path.read_bytes() == build()
    capsys.readouterr()


def test_cli_eb_asm_against_a_version_3_donor_exits_2(tmp_path, capsys):
    from ff9mapkit.cli import _cmd_eb_asm
    donor, src = tmp_path / "donor.eb.bytes", tmp_path / "x.ebs"
    donor.write_bytes(v3_whole())
    src.write_text(_v3_src(), encoding="utf-8")
    assert _cmd_eb_asm(_ns(src=str(src), out=str(tmp_path / "o.eb"), against=str(donor),
                           verify_against=None)) == 2
    assert "version-3 container layout" in capsys.readouterr().err


def test_cli_disasm_reads_a_version_3_file_and_says_so(tmp_path, capsys):
    from ff9mapkit.cli import _cmd_disasm
    p = tmp_path / "x.eb.bytes"
    p.write_bytes(v3_append())
    assert _cmd_disasm(argparse.Namespace(file=str(p), all=True, entry=None)) == 0
    out = capsys.readouterr().out
    assert "container version 3" in out and "append file" in out
    assert "id=1000" in out and "append=3" in out
    assert "ENTRY 0: (empty" in out and "ENTRY 3:" in out
