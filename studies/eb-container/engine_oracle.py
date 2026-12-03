"""Does the ENGINE read a version-3 `.eb` the way the kit does?   py engine_oracle.py [--managed DIR] [--break]

No file in Memoria's version-3 container exists on this machine, so the kit's reader is checked against
the engine's own compiled loader instead of against a sample. For each case (one whole script, then
any append files), `engine_oracle.ps1` loads a built `Assembly-CSharp.dll` -- no game is launched --
and calls `EventEngineUtils.SetupEventData` on the bytes. Three readings must then agree:

  engine  what the compiled loader holds afterwards (entry count, every table row, every entry's
          bytes, the per-file index maps)
  port    `engine_loader.py`, the same loader ported from the C# source: the written-down merge
  kit     `ff9mapkit.eb.model.EbScript(..., memoria=True)`, one file at a time

`engine == port` on every case proves the port (and so the study's account of the merge);
`port == kit` on every FILE proves the kit reads each row and each body where the engine does. The
whole script's rows are also compared kit-to-engine directly.

The version-3 files come from `tests/test_eb_container.hw_write_steam`, the port of Hades Workshop's
writer, plus two that the writer would never lay out. A few REAL stock binaries from the install are
run too when it is reachable: the same comparison on bytes nobody here wrote.

`--break` counts a version-3 file's entry offsets from the table's START in the port (the stock rule):
the engine must then disagree with it, or this oracle cannot fail.

WHICH ENGINE. `--managed` defaults to the install's `x64/FF9_Data/Managed`. That DLL is our build
(upstream c716e1fa plus the patch stack), and the stack leaves `EventEngineUtils.cs`, `ObjTable.cs`,
`AssetManager.cs` and `Comn.cs` exactly as upstream wrote them (`git diff --stat HEAD` on the shared
clone is empty for all four), so the loader that runs here is stock v2026.11.09's.
"""
from __future__ import annotations

import base64
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(KIT / "tests"))
sys.path.insert(0, str(HERE))

import ff9mapkit  # noqa: E402
import engine_loader as port  # noqa: E402
import test_eb_container as T  # noqa: E402
from ff9mapkit.eb.model import EbScript, read_layout  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__


def cases() -> list:
    """(name, [file bytes: the whole script first, then append files in the order the engine reads them])."""
    m = T.more_files()                                    # the shapes the tests also round-trip
    twelve, patch1, patch2, permuted, hit0 = m["twelve"], m["patch1"], m["patch2"], m["permuted"], m["hit0"]

    lay = read_layout(T.v3_whole())

    def swap_bodies(b):
        del b[lay.body_base:]
        b += T.NPC + T.NPC + b"\xAA\xBB\xCC" + T.MAIN
        struct.pack_into("<HH", b, lay.table_off + 0 * 17 + 9, 2 * len(T.NPC) + 3, len(T.MAIN))
        struct.pack_into("<HH", b, lay.table_off + 2 * 17 + 9, 0, len(T.NPC))
        struct.pack_into("<HH", b, lay.table_off + 3 * 17 + 9, len(T.NPC), len(T.NPC))

    out = [
        ("stock alone", [T.stock()]),
        ("stock, 12 rows (the player band)", [twelve]),
        ("v3 whole alone", [T.v3_whole()]),
        ("v3 whole, bodies out of order", [T._relaid(T.v3_whole(), swap_bodies)]),
        ("v3 whole, ids not the row index, append bits set", [permuted]),
        ("stock + append", [T.stock(), T.v3_append()]),
        ("v3 whole + append", [T.v3_whole(), T.v3_append()]),
        ("stock + two appends", [twelve, patch1, patch2]),
        ("stock + two appends, other order", [twelve, patch2, patch1]),
        ("v3 whole with permuted ids + append hitting id 0", [permuted, hit0]),
        ("append file with no body at all", [T.stock(), m["no_body"]]),
    ]
    out += real_stock()
    return out


def fixture_cases() -> list:
    """Files the kit and the engine are KNOWN to read differently, and why that is left alone. A
    stock-layout file whose byte 2 is 0 or 1: no real file is one, but some thirty test modules build
    fixtures that way, and the kit reads them as stock (it always has; the engine before v2026.11.09
    never looked at the byte). This engine reads their rows as 17-byte ones: a short file runs it off
    the end (it throws), a long one gives it garbage. Each must come out as the engine and the port
    alike (both throwing counts) and the kit NOT like the engine: that is what keeps the note in
    `model.Layout.version_note` honest."""
    out = []
    for v in (0, 1):
        short = bytearray(T.more_files()["twelve"])       # 12 rows * 17 bytes runs past the end: a throw
        short[2] = v
        out.append((f"FIXTURE: stock layout, byte 2 = {v}, short", [bytes(short)]))
        long = bytearray(T.stock() + bytes(64))           # 5 rows * 17 fit inside the file: garbage rows
        long[2] = v
        out.append((f"FIXTURE: stock layout, byte 2 = {v}, long", [bytes(long)]))
    return out


def real_stock() -> list:
    """A few stock binaries straight from the install: the first, middle and last of each group."""
    try:
        from ff9mapkit import extract
        bundle = extract._events_bundle()
        env = extract._load_env(extract._streaming_assets() / bundle)
    except Exception as ex:                               # noqa: BLE001 -- no install: the synthetic cases stand
        print(f"(no install reachable -- real stock binaries skipped: {ex})")
        return []
    groups: dict = {}
    for k, obj in env.container.items():
        kl = k.lower()
        if "eventbinary/" in kl and kl.endswith(".eb.bytes") and "/us/" in kl:
            groups.setdefault(kl.split("eventbinary/")[1].split("/")[0], []).append((kl, obj))
    out = []
    for g in sorted(groups):
        rows = sorted(groups[g])
        for kl, obj in (rows[0], rows[len(rows) // 2], rows[-1]):
            out.append((f"REAL {g}: {kl.rsplit('/', 1)[1]}", [extract._raw_bytes(obj.read())]))
    return out


def port_rows(res: dict) -> list:
    return [dict(memoria_id=t.memoria_id, player_link=t.player_link, append_mode=t.append_mode, ofs=t.ofs,
                 size=t.size, varn=t.varn, flags=t.flags, pad=t.pad, mod_index=t.mod_index, data=d)
            for t, d in zip(res["table"], res["data"])]


def kit_rows(data: bytes) -> list:
    """One file as the kit reads it, in the engine's field names (NONE is 255 there, negative here)."""
    eb = EbScript.from_bytes(data, memoria=True)
    out = []
    for e in eb.entries:
        row = eb.layout.slot_off(e.index) + eb.layout.slot_size - 8
        out.append(dict(memoria_id=e.memoria_id, player_link=e.player_link if e.player_link >= 0 else port.NONE,
                        append_mode=e.append_mode, ofs=e.off, size=e.size, varn=e.loc, flags=e.flags,
                        pad=int.from_bytes(data[row + 6:row + 8], "little"),
                        data=data[e.abs_start:e.abs_end]))
    return out


def port_file_rows(data: bytes, broken: bool) -> list:
    """One file as the PORT reads it when it is not the whole script: every row with its own append bits."""
    br = port.Reader(data)
    version, _mode, count = port.read_event_data_header(br)
    base = br.pos
    table = []
    for i in range(count):
        t = port.ObjTable()
        t.read_data(br, i, count, version == port.FORMAT_EB_VERSION_VANILLA)
        table.append(t)
    if version > port.FORMAT_EB_VERSION_VANILLA and not broken:
        base = br.pos
    out = []
    for t in table:
        br.pos = base + t.ofs
        out.append(dict(memoria_id=t.memoria_id, player_link=t.player_link, append_mode=t.append_mode, ofs=t.ofs,
                        size=t.size, varn=t.varn, flags=t.flags, pad=t.pad, data=br.read_bytes(t.size)))
    return out


def diff(a: list, b: list, keys) -> list:
    bad = []
    if len(a) != len(b):
        return [f"{len(a)} rows vs {len(b)}"]
    for i, (x, y) in enumerate(zip(a, b)):
        for k in keys:
            if x[k] != y[k]:
                bad.append(f"row {i} {k}: {x[k] if k != 'data' else x[k].hex()[:24]} vs "
                           f"{y[k] if k != 'data' else y[k].hex()[:24]}")
    return bad


FIELDS = ("memoria_id", "player_link", "append_mode", "ofs", "size", "varn", "flags", "pad", "data")


def main() -> int:
    argv = sys.argv[1:]
    broken = "--break" in argv
    if "--managed" in argv:
        managed = Path(argv[argv.index("--managed") + 1])
    else:
        from ff9mapkit import config
        managed = config.find_game_path(None) / "x64" / "FF9_Data" / "Managed"
    todo = cases()
    known_apart = fixture_cases()
    apart_names = {n for n, _ in known_apart}
    todo += known_apart
    with tempfile.TemporaryDirectory() as tmp:            # cwd too: the engine's logger writes beside the process
        vec, res = Path(tmp) / "vectors.json", Path(tmp) / "results.json"
        vec.write_text(json.dumps([{"name": n, "files": [base64.b64encode(f).decode() for f in fs]}
                                   for n, fs in todo]), encoding="utf-8")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(HERE / "engine_oracle.ps1"), "-Managed", str(managed), "-Vectors", str(vec),
                            "-Out", str(res)], cwd=tmp, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[:800])
        if r.returncode or not res.is_file():
            return 2
        doc = json.loads(res.read_text(encoding="utf-8-sig"))

    bad = 0
    files_checked = 0
    for (name, files), got in zip(todo, doc["cases"]):
        problems = []
        threw = ""
        if got["err"]:
            try:                                          # a throw is an agreement only when the port throws too
                port.setup_event_data(files, v3_base_is_table_start=broken)
                port_threw = False
            except port.EndOfStream:
                port_threw = True
            if name in apart_names and port_threw and "EndOfStream" in got["err"]:
                threw = "  [the engine's loader THROWS on it (EndOfStream), as the port does; the kit reads it as stock]"
            else:
                problems.append(f"engine threw: {got['err']}" + ("" if port_threw else " (the port did not)"))
        else:
            eng = [dict(r, data=base64.b64decode(r["data"])) for r in got["rows"]]
            eng_index = [[int(x) for x in s.split(",")] if s else [] for s in got["indexing"]]
            want = port.setup_event_data(files, v3_base_is_table_start=broken)
            problems += [f"engine vs port: {p}" for p in diff(eng, port_rows(want), FIELDS + ("mod_index",))]
            if got["count"] != want["count"]:
                problems.append(f"engine count {got['count']} vs port {want['count']}")
            if eng_index != want["indexing"]:
                problems.append(f"engine indexing {eng_index} vs port {want['indexing']}")
            if got["modes"] != [port.get_file_mode(f) for f in files]:
                problems.append(f"engine file modes {got['modes']} vs port {[port.get_file_mode(f) for f in files]}")
            if name in apart_names:                       # a fixture: the kit must NOT agree with the engine
                if not diff(kit_rows(files[0]), eng, ("ofs", "size", "data")):
                    problems.append("the kit and the engine read this fixture alike: the note in "
                                    "model.Layout.version_note is no longer true")
            elif len(files) == 1:                         # the whole script alone: kit against the engine directly
                kit = kit_rows(files[0])
                problems += [f"kit vs engine: {p}" for p in
                             diff(kit, eng, tuple(k for k in FIELDS if k != "append_mode"))]
        for f in files:                                   # every file: kit against the port, append bits included
            files_checked += 1
            if name not in apart_names:
                problems += [f"kit vs port: {p}" for p in diff(kit_rows(f), port_file_rows(f, broken), FIELDS)]
        bad += bool(problems)
        print(f"{'FAIL' if problems else 'ok  '}  {name}" + threw
              + ("  [engine == port; the kit reads it as stock, the engine does not]"
                 if not problems and not threw and name in apart_names else "")
              + (f"  [{got['count']} entries, indexing {got['indexing']}]" if not problems and len(files) > 1 else ""))
        for p in problems[:6]:
            print(f"        {p}")
    print(f"{len(todo) - bad} of {len(todo)} cases agree ({files_checked} files read three ways)"
          + ("  -- BREAK: the port counted version-3 offsets from the table start" if broken else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
