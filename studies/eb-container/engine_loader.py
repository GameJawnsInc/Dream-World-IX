"""Memoria v2026.11.09's `.eb` loader, ported statement for statement.

Source (upstream commit c716e1fa; our patch stack does not touch these files):

  * `Assembly-CSharp/Global/Event/Engine/EventEngineUtils.cs`: `GetFileMode`, `ReadEventDataHeader`,
    `SetupEventData`
  * `Assembly-CSharp/Global/Objects/ObjTable.cs`: `ReadData`, `IsVanillaEntry`
  * `Assembly-CSharp/Global/Asset/AssetManager.cs`: `LoadEventScriptFiles` (the branch taken when
    `[Mod] MergeScripts` is 0, the default)

This is the study's written-down MERGE: what the engine holds after it has read every script file a
field has. `engine_oracle.py` runs the engine's own compiled loader on the same bytes and requires
the two to agree, so this port is checked, not trusted. It is a reference, not kit code: the kit
reads one file at a time and does not merge.
"""
from __future__ import annotations

from dataclasses import dataclass

FORMAT_EB_VERSION_VANILLA = 2
NONE = 255          # CharacterId.NONE (Byte.MaxValue)
BEATRIX = 11        # CharacterId.Beatrix


class EndOfStream(Exception):
    """BinaryReader ran off the end of the file (the engine throws EndOfStreamException)."""


class Reader:
    """The parts of BinaryReader over a MemoryStream the loader uses."""

    def __init__(self, data: bytes):
        self.data = bytes(data)
        self.pos = 0

    def _take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise EndOfStream(f"read of {n} at {self.pos} past {len(self.data)}")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b

    def byte(self) -> int:
        return self._take(1)[0]

    def u16(self) -> int:
        return int.from_bytes(self._take(2), "little")

    def i32(self) -> int:
        return int.from_bytes(self._take(4), "little", signed=True)

    def read_bytes(self, n: int) -> bytes:
        """ReadBytes returns what is there: fewer bytes (or none) at the end, never an exception."""
        b = self.data[self.pos:self.pos + n] if self.pos < len(self.data) else b""
        self.pos += len(b)
        return b


@dataclass
class ObjTable:
    memoria_id: int = 0
    player_link: int = NONE
    append_mode: int = 0
    ofs: int = 0
    size: int = 0
    varn: int = 0
    flags: int = 0
    pad: int = 0
    mod_index: int = 0

    def read_data(self, br: Reader, index: int, entry_count: int, vanilla_format: bool) -> None:
        if vanilla_format:
            self.memoria_id = index
            if index + 1 >= entry_count:
                self.player_link = BEATRIX
            elif index + 9 >= entry_count:
                self.player_link = index + 9 - entry_count
            else:
                self.player_link = NONE
            self.append_mode = 0
        else:
            self.memoria_id = br.i32()
            linknum = br.i32()
            self.player_link = linknum if linknum >= 0 else NONE
            self.append_mode = br.byte()
        self.ofs = br.u16()
        self.size = br.u16()
        self.varn = br.byte()
        self.flags = br.byte()
        self.pad = br.u16()

    @property
    def is_vanilla_entry(self) -> bool:
        return 0 <= self.memoria_id < 1000


def get_file_mode(data: bytes) -> int:
    """-1 = not a script; 0 = a whole script (any stock file, or version > 2 with mode 0); else the
    file's mode byte: an append file."""
    br = Reader(data)
    if br._take(2) != b"EV":
        return -1
    version = br.byte()
    return br.byte() if version > FORMAT_EB_VERSION_VANILLA else 0


def read_event_data_header(br: Reader):
    """-> (version, mode, count). Leaves the reader at the entry table."""
    version, mode, count = FORMAT_EB_VERSION_VANILLA, 0, 0
    if br._take(2) != b"EV":
        return version, mode, count          # the engine logs an error and reads nothing
    version = br.byte()
    mode = 0
    if version > FORMAT_EB_VERSION_VANILLA:
        mode = br.byte()
    count = br.byte()
    if mode == 0:
        br.pos += 124                         # Seek(124, Current): the header + name block
    return version, mode, count


def load_order(files_high_to_low: list) -> list:
    """`AssetManager.LoadEventScriptFiles`, MergeScripts off. In: every copy of one script the mod
    folders hold, HIGHEST priority first. Out: the list `SetupEventData` reads -- the whole script
    first (the highest-priority file whose mode is 0), then every append file from the LOWEST
    priority to the highest, so the highest-priority patch is applied last. No whole script = no
    script at all."""
    script_files, base = [], None
    for f in files_high_to_low:
        mode = get_file_mode(f)
        if mode < 0:
            continue
        if mode > 0:
            script_files.append(f)
        elif base is None:
            base = f
    if base is None:
        return []
    script_files.append(base)
    script_files.reverse()
    return script_files


def setup_event_data(script_files: list, *, v3_base_is_table_start: bool = False) -> dict:
    """What the engine holds after reading ``script_files`` (the whole script, then the append files).

    ``v3_base_is_table_start`` is the oracle's CALIBRATION BREAK: it counts a version-3 file's entry
    offsets from the table's start, the stock rule, which is wrong for that container."""
    entry_table: list = []
    entry_data: list = []
    entry_indexing: list = []
    if not script_files:
        return {"count": 0, "table": [], "data": [], "indexing": []}

    main = Reader(script_files[0])
    version, _mode, entry_count = read_event_data_header(main)
    base_pos = main.pos
    base_count = entry_count
    indexing = [0] * entry_count
    for i in range(entry_count):
        t = ObjTable()
        t.read_data(main, i, entry_count, version == FORMAT_EB_VERSION_VANILLA)
        t.append_mode = 0                     # the whole script's append bits are thrown away
        t.mod_index = 0
        entry_table.append(t)
        indexing[i] = i
    if version > FORMAT_EB_VERSION_VANILLA and not v3_base_is_table_start:
        base_pos = main.pos                   # offsets count from the END of the table
    for i in range(entry_count):
        main.pos = base_pos + entry_table[i].ofs
        entry_data.append(main.read_bytes(entry_table[i].size))
    entry_indexing.append(indexing)

    for script_index in range(1, len(script_files)):
        patch = Reader(script_files[script_index])
        version, _mode, patch_count = read_event_data_header(patch)
        patch_table = []
        base_pos = patch.pos
        indexing = [0] * patch_count
        for i in range(patch_count):
            t = ObjTable()
            t.read_data(patch, i, patch_count, version == FORMAT_EB_VERSION_VANILLA)
            t.mod_index = script_index
            patch_table.append(t)
        if version > FORMAT_EB_VERSION_VANILLA and not v3_base_is_table_start:
            base_pos = patch.pos
        for i in range(patch_count):
            replace_old = -1
            if patch_table[i].is_vanilla_entry:
                for j in range(base_count):   # only the whole script's own rows are candidates
                    if patch_table[i].memoria_id == entry_table[j].memoria_id:
                        replace_old = j
                        break
            indexing[i] = replace_old
            if (patch_table[i].append_mode & 1) == 0:
                continue                      # a row that only NAMES an entry: no body is read
            patch.pos = base_pos + patch_table[i].ofs
            if replace_old >= 0:
                entry_data[replace_old] = patch.read_bytes(patch_table[i].size)
                entry_table[replace_old] = patch_table[i]
            else:
                indexing[i] = entry_count
                entry_data.append(patch.read_bytes(patch_table[i].size))
                entry_table.append(patch_table[i])
                entry_count += 1
        entry_indexing.append(indexing)

    return {"count": entry_count, "table": entry_table, "data": entry_data, "indexing": entry_indexing}
