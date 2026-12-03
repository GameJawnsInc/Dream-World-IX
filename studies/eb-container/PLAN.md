# The second `.eb` container layout (Memoria v2026.11.09)

> **Status (2026-12-03): done, offline.** The layout is written down from two sources that agree (the
> engine's reader, the tool's writer). The kit refuses such a file by name everywhere it would have
> misread it, and `eb-src` / `eb-asm` / `disasm` read it and round-trip it byte for byte. The reading is
> checked against the engine's own compiled loader, not against a sample: **no file in this layout exists
> on this machine, none was produced by the real tool, and none was loaded by the game.**

## What this is

Memoria v2026.11.09 (upstream `c716e1fa`) reads event scripts (`.eb`) in two container layouts. The
second arrived in upstream commit `940e4b41`, "Preparation for Hades Workshop v0.52" (2026-09-01). The kit
knew only the first, and kept header byte 2 as an opaque value (`eb-src` printed it as `.byte2 N`), so a
file in the second layout was parsed as if it were stock.

The kit itself writes the stock layout, which the engine still reads. Nothing the kit ships was wrong.
This is about files made by other tools.

## Where the layout was read from

| Side | Source | What it is |
|---|---|---|
| reader | `C:\gd\FFIX\Memoria\Assembly-CSharp\Global\Event\Engine\EventEngineUtils.cs`: `FORMAT_EB_VERSION_VANILLA`, `GetFileMode`, `ReadEventDataHeader`, `SetupEventData`; `Global\Objects\ObjTable.cs`: `ReadData`; `Global\Asset\AssetManager.cs`: `LoadEventScriptFiles` | what the game does with the bytes |
| writer | Hades Workshop `Source/Scripts.cpp`: `ScriptDataStruct::WriteSteam(f, uselatestversion, lang)`, `SCRIPT_VERSION_PENTRY` = 3 (upstream `Tirlititi/Hades-Workshop`, commit `7bd2478` "Version 0.52"; the function is the same text at `f428246`) | what produces such files |

The local Hades Workshop clone (`C:\gd\FFIX\Hades-Workshop`, at `c5a6790` "Road to v0.51") predates the
writer. Upstream was read from a shallow clone in a scratch directory; it was not built or run.

Our patch stack does not touch the reader: `git diff --stat HEAD` on the shared clone is empty for
`EventEngineUtils.cs`, `ObjTable.cs`, `AssetManager.cs` and `Comn.cs`.

## The layout

All integers little-endian. "Version" is header byte 2.

| | stock (version 2) | version 3, mode 0 (a whole script) | version 3, mode not 0 (an append file) |
|---|---|---|---|
| `[0]` | `EV` | `EV` | `EV` |
| `[2]` | `2` | `3` | `3` |
| `[3]` | entry count | mode = `0` | mode (Hades Workshop writes `1`) |
| `[4]` | header + name block, 124 bytes | entry count | entry count |
| next | | header + name block, 124 bytes | (no name block) |
| entry table at | 128 | 129 | 5 |
| row size | 8 | 17 | 17 |
| an entry's `off` counts from | the table's START | the table's END | the table's END |

A version-3 row is nine new bytes followed by the stock eight:

| bytes | field | meaning |
|---|---|---|
| i32 | `memoria_id` | 0 to 999: an entry of the stock script, named by its stock index. 1000 and up: an entry a mod added (the tool's comment says "0-63" and "1000+"; the engine's test is `0 <= id < 1000`) |
| i32 | player link | the playable character the entry is (`CharacterId`: 0 Zidane ... 11 Beatrix); negative = none |
| u8 | `append_mode` | bit 0: the row carries a body the merge takes. Bit 1: the engine starts the entry itself |
| u16 u16 | `off`, `size` | as stock, but `off` from the table's end |
| u8 u8 u16 | variable count, flags, pad | as stock |

Entry bodies (type byte, function count, function table, bytecode) are the same in both.

For a stock file the engine derives the three new values from the row's place: `memoria_id` is the row's
index, the last row is linked to Beatrix (11), the eight before it to characters 0 to 7, every other row
to no one, and `append_mode` is 0.

A version other than 2 or 3: nothing writes one. The engine reads anything above 2 as version 3. Below 2
it reads a stock header and then 17-byte rows (`ReadData` is told "stock" only when the byte is exactly
2), which is neither layout: see "Byte 2 below 2" under what the kit does now.

## How the engine loads a field's script

1. **Which files.** `LoadEventScriptFiles` collects every copy of the script the mod folders hold, highest
   priority first, and asks each for its mode (`GetFileMode`: byte 3 when the version is above 2, else 0).
   The whole script is the highest-priority file whose mode is 0. Every file whose mode is not 0 is an
   append file, and all of them are kept. With no whole script there is no script. The list handed on is
   the whole script, then the append files from the LOWEST priority to the highest, so the
   highest-priority patch is applied last. (This is the path when `[Mod] MergeScripts` is 0, the default.
   The other path, a binary diff merge upstream itself warns against, was not studied.)
2. **The whole script** is read row by row. Its `append_mode` bytes are thrown away (set to 0).
3. **Each append file, row by row.** If the row's id is a stock id, the engine looks for the row of the
   whole script (only its own rows, not ones added by an earlier patch) with the same id.
   - Bit 0 clear: nothing is read. The row only gives the file a name for that entry (see 4).
   - Bit 0 set, a match found: the row and its body REPLACE that entry.
   - Bit 0 set, no match (or not a stock id): the row and its body are ADDED as a new entry at the end.
     Two patches that each add "1000" add two entries: added entries are never matched to each other.
4. **Each file keeps an index map**: its own row number to the merged entry number, or -1 for a row that
   was neither matched nor added. A reference to an object by number is translated through the map of
   the file the running entry came from (`GetObjByUID(uid, GetObjectModIndex(obj))`); a -1 logs "not
   registered". As read at their call sites, the three Init opcodes (`0x07` / `0x08` / `0x09`) pass their
   entry operand to the merged table without that translation. That was not traced further and nothing
   was run.
5. **Bit 1** (`append_mode & 2`): after Main_Init has run any Init opcode, the engine starts every merged
   entry that has the bit, by its type byte (2 an object, 1 a region, anything else a code thread). Since
   the whole script's bits are zeroed, only an entry that came from an append file can have it. The
   tool's comment: "auto-init the entry without changing Main_Init".

`studies/eb-container/engine_loader.py` is that loader ported statement for statement, and
`engine_oracle.py` holds it to the engine (below).

## What writes such files

Hades Workshop 0.52 and later, `WriteSteam` with `uselatestversion` true:

- its mod export as loose files (`CreateSteamMod`, `assetformat == 1`): every MODIFIED field, battle and
  world script;
- the scripts of fields and battles it adds (`CreateSteamCustomFieldAssets`,
  `CreateSteamCustomBattleAssets`, `FieldAdditionDataStruct::ExportAssets`,
  `BattleAdditionDataStruct::ExportAssets`);
- its command line, `parse INPUT.txt OUTPUT.eb.bytes` (the stock layout only with a third argument,
  `vanilla`).

It still writes the stock layout when it rewrites the game's own archive (`assetformat == 0`). A file is
an append file when the script's "Append mode" box is on; "Include entry" is bit 0 and "auto-init" is
bit 1. Its own reader of a per-language `.eb.bytes` does not branch on the version: it reads the game's
files, which are stock.

So a mod made with a current Hades Workshop carries version-3 scripts, whole or append.

**No sample was found.** Upstream Memoria ships 87 `.eb.bytes` files in its patcher, all version 2.

## What was measured

`byte2_census.py` (read-only), 2026-12-03:

| Where | Files | Byte 2 |
|---|---|---|
| the stock corpus (`p0data7.bin`): field 5726, battle 3934, world 93 | 9753 | all 2 |
| loose `.eb` / `.eb.bytes` under the game install (every mod folder: ours, Moguri) | 1361 | all 2 |
| under `C:\gd\FFIX` (the Memoria clones, old exports) | 1054 | all 2 |
| under this worktree | 14 | all 2 |

So byte 2 alone tells the two layouts apart, and no stock data forbids the test. `eb-src --verify-all`
now enforces part of the first row: a stock binary that said 3 or more would fail it. One that said 0 or
1 would still pass (see "Byte 2 below 2"); this census is the measurement for those.

**What the old code did with a version-3 file** (the pre-change package, run on the test files):

- a whole script (mode 0): parsed WITHOUT error as a stock file with 0 entries (the mode byte read as the
  count). `eb-src` said "no non-empty entries". `edit.append_entry` wrote 350 bytes and raised nothing:
  the file was corrupted silently.
- an append file (mode 1): `IndexError: index out of range`, from both the parser and the editor.

## What the kit does now

- **`eb/model.py`.** `read_layout(data)` derives the container from the header the way
  `ReadEventDataHeader` does. `EbScript(data)` REFUSES anything but the stock layout with
  `EbLayoutError` (a `ValueError`), which names the container and what reads it. `EbScript(data,
  memoria=True)` reads version 3: `version`, `mode`, `is_append_file`, `layout`, and per entry
  `memoria_id`, `player_link`, `append_mode`, `included`, `autostart`. A stock entry gets the values the
  engine derives for it. A version above 3 is refused in both modes.
- **Why refuse by default.** Every editor in `eb/edit.py`, and `eventscan.py` under the logic map, index
  the stock table by hand (`ENTRY_TABLE_OFF + i * 8`). On a version-3 file that lands in the name block.
  `edit._as_bytes`, the one gate every editor takes its bytes through, now calls
  `require_stock_layout`, so an `EbScript` read with `memoria=True` cannot be handed to an editor either.
  `eblint.lint_eb` reports the refusal as one named error, not as "malformed".
- **`eb-src` / `eb-asm`.** A version-3 source starts with `.container 3 mode=M`. Every `.entry` line
  carries `id=` `link=` `append=`; an append file has no `.name`; an `EMPTY` row may carry `loc=`
  `flags=` `pad=`. Offsets count from the table's end. The derived layout is the writer's: bodies in row
  order from offset 0, an `EMPTY` row's offset where the next body would go, 0 for a row an append file
  leaves out. A file that differs still round-trips, through `off=` and `.gap`. Comments say what the
  engine does with each row. The stock grammar is unchanged except that `.byte2 N` no longer carries
  any value: 3 and above are refused with the reason (see "Byte 2 below 2" for 0 and 1).
- **`eb-asm --against`** refuses a version-3 donor by name (its splice is the stock-layout editor).
- **`disasm`** reads version 3 and prints the container and each row's three values.
- **Not done on purpose:** the logic map, lint, fork, import and every content injector still read the
  stock layout only. For a version-3 file `eb-src` therefore prints instruction comments and row
  comments, but no entry or routine labels, and says so in its first line.
- **Byte 2 below 2.** No real file says 0 or 1, but about thirty test modules build stock-layout
  fixtures by hand and leave the byte 0 (`bytearray(0x80)`, then `EV` and a count). Refusing those would
  have broken the suite for a value no script has, so the kit still reads 0 and 1 as the stock layout,
  as it always did, and `eb-src` still carries the byte (`.byte2 0`). What changed is that it now says
  what the byte means: this engine does NOT load such a file. The engine check below shows it: on a
  short file the loader throws `EndOfStreamException` (twelve 17-byte rows run past the end), on a long
  one it reads garbage rows. The engine before v2026.11.09 never looked at the byte. The kit writes 2
  (every loose script the kit deployed into the install says 2). Above 3 is refused.
- **The editors never asked for the `EV` magic** (a test hands them a zeroed buffer) and still do not:
  the guard refuses a real `.eb` in another container, and nothing else.

An append file, as `eb-src` prints it (a synthetic one):

```
.ebs 1
.container 3 mode=1  # Memoria container version 3, an APPEND file: no name block; the engine merges it ...
.entry 0 EMPTY loc=4 id=0 link=-1 append=0  # names the whole script's entry with id 0; carries no body
.entry 1 type=2 loc=3 flags=1 id=2 link=-1 append=1  # replaces the whole script's entry with id 2 ...
.func 0
RET()
.func 3
WindowSync(0, 0, 501)
RET()
.entry 2 EMPTY id=7 link=5 append=0  # names the whole script's entry with id 7; ...; playable character: Quina
.entry 3 type=1 loc=0 flags=0 id=1000 link=-1 append=3  # added as a new entry; started by the engine after Main_Init
.func 0
WindowSync(0, 0, 777)
RET()
```

## The proof

1. **Two sources, read independently.** The reader (C#) and the writer (C++) describe the same bytes.
2. **An independent construction.** `tests/test_eb_container.hw_write_steam` is the writer ported
   statement for statement. The test files come from it, not from the kit's assembler.
3. **The engine's own loader.** `engine_oracle.py` loads a built `Assembly-CSharp.dll` (no game is
   launched) and calls `EventEngineUtils.SetupEventData` on each case, then compares three readings:
   the engine, the ported loader, the kit. 2026-12-03: **24 of 24 cases agree, 32 files read three
   ways**, on two builds of the DLL (the live install's, sha256 `f6b4e4c2...`, and the instance root
   `C:\gd\ff9-inst\rebased`, `8115b517...`). The cases: stock alone; a 12-row stock file (the player
   band); a whole version-3 script; one with its bodies out of order; one whose ids are not the row
   index and whose append bits are set; stock plus an append file; version-3 whole plus an append file;
   stock plus two append files in both orders (replace twice, add "1000" twice, a named-only row, a
   negative id); an append file with no body at all; nine real stock binaries (three each of field,
   battle, world); and four fixtures with byte 2 of 0 or 1, where the required outcome is the opposite:
   the engine and the port alike (both throw, or both read garbage) and the kit NOT like the engine.
4. **The oracle can fail.** `--break` makes the port count version-3 offsets from the table's start:
   all eight version-3 cases then fail (16 of 24), exit 1.
5. **Tests** (`ff9mapkit/tests/test_eb_container.py`): the refusals, the reading, the round trip whole
   and append, layouts the writer would not produce, 300 seeded random files (any mode, id, link and
   append byte, read back and round-tripped), the grammar's errors, the CLI, and the oracle itself as a
   test that skips without an install. The module does not import against the old package, and the
   behaviours it pins are the ones measured above. Two mutations of a scratch copy were tried and both
   are caught: the reader counting version-3 offsets from the table's start (3 tests fail), and the
   assembler deriving a left-out row's offset from the cursor (the random test fails).
6. **The standing gate**: see "Checks run".

## Checks run (2026-12-03, in the worktree, after `extract-templates`)

- `py -m ff9mapkit eb-src --verify-all`, on the committed package (every file of it last written before
  the run began): **9753 of 9753 binaries round-trip byte-exact** (battle 3934, field 5726, world 93),
  73 `raw=` entries, the stock baseline; 21 minutes. An earlier run, before byte 2 of 0 and 1 was let
  back in, gave the same line.
- `tests/test_eb_container.py`: 75 passed, none skipped (the engine check ran, against the live install).
- `tests/test_ebsrc.py` + `tests/test_cmdasm.py`: in the batch below. Four places in `test_ebsrc.py`
  changed, all of them where byte 2 = 7 or 9 was round-tripped as an opaque value.
- A batch of 41 test files, 1955 passed, 2 skipped (both `test_storyseed.py`, "census not generated": a
  research file a fresh worktree does not have). It is every test module that builds a script header by
  hand (31), plus the script tooling's own files (`test_cmdasm`, `test_regen_optables`,
  `test_eb_memoria_2026_11`, `test_labelasm`, `test_pressclosure`, `test_exprasm`, `test_disasm`) and
  `test_forkreport`, `test_storyseed`, `test_journal`, `test_behavior`. `test_harness*.py` and
  `test_coop_*.py` were left out (the fake-game timing family); from `test_harness_netsync.py` the two
  tests that build a byte-2-zero script, and the 126 "dress" tests, were run alone and pass.
- A second batch of 14 other script consumers (ledger, behavior, journal, fork donor, verbatim NPC, jump,
  ladder, mechanism, gateway, region laws, import, deploy script): 696 passed.
- `engine_oracle.py`: 24 of 24 on both DLL builds; `--break`: 16 of 24, exit 1.
- The 15 test files the repo's full-suite rule itself names as the byte-level core (`test_battle_bgm`,
  `test_content`, `test_eventscan`, `test_forkreport`, `test_jump`, `test_ladder`, `test_logic_map`,
  `test_mognetdonor`, `test_object_graft`, `test_platform`, `test_player_graft`, `test_playerswap`,
  `test_savepoint`, `test_spawn`, `test_textcarry`): 517 passed, none skipped. A fresh worktree does not
  collect these at all without templates; 517 is more than the 479 that trap hides, so they collected.
- The 77 remaining test files that name the script reader or the editors (`EbScript`, `eb.edit`, the
  `eb` package) and are not the fake-game family: 2749 passed, 7 skipped (six by design in
  `test_opcodes_settextvar_expr`, one "field 950 camera not cached").
- **The full kit suite was not run** (the task said not to). The diff touches `eb/model.py` and
  `eb/edit.py`, which every fork, graft and content module sits on, so the rule for a change to the
  byte-level core applies to it. What stands in for the full run is the list above: about 5,800
  distinct tests in 140 whole files, which is every test file that names the reader or the editors
  except five of the fake-game family (`test_harness*.py`, `test_coop_*.py`; `test_harness_netsync.py`
  was run in part, 128 tests). Not run: the other 380 files, about 13,000 tests. A test can reach the
  reader without naming it (a build, a deploy), so this is a wide subset, not a proof. The last nightly
  took 171 minutes and a full run holds the gate's lock, so it was left to the nightly after a merge.

Two existing tests failed on the way and each changed the design, not the test:
`test_labelasm.test_append_entry_boundary_at_255` hands the editor a buffer with no `EV` magic (so the
guard asks for the magic first), and the thirty-odd fixtures with byte 2 = 0 (so 0 and 1 stay readable).

## Not verified

- **No file in this layout was loaded by the game.** The engine check runs the loader's managed code out
  of process. It does not run a script, start an entry, or exercise the index maps.
- **No file the real tool wrote was read.** Hades Workshop was not built or run. Its layout rules
  (offsets, the 0 / 0 row of an append file, the name block) are read from its source and held to the
  engine's reader, which is a different thing from holding them to its output. `off=` and `.gap` carry
  any file that differs.
- **A file the kit assembles in this layout** (`eb-asm` from a `.container 3` source) has been read by
  the engine's loader only through the cases above, and never by a game.
- The claims in "How the engine loads" about object references and the Init opcodes are read from call
  sites, not traced through, and not run.
- The `MergeScripts = 1` path was not studied.
- The engine's own `EventEngineUtils.BinaryScript` (used by `EventState.FindVariableInFieldScriptUsage`,
  a debug search) still assumes the stock layout. Noted, not acted on.
- The build of the DLL the oracle ran is ours (upstream plus the patch stack), not stock: the stack
  leaves the four loader files alone, which is why it counts.

## Left for later

- Reading a version-3 WHOLE script into the rest of the kit (logic map, fork, import): convert it to the
  stock layout first. The two hold the same entries; what is lost is ids that are not the row index and
  links that are not the stock band.
- Merging: produce what the engine holds after a whole script and its append files. The port in
  `engine_loader.py` is the specification. A merged script is not a file the stock layout can express
  when the patches' references go through their index maps.

## Files

- `PLAN.md` this note.
- `byte2_census.py` the measurement.
- `engine_loader.py` the engine's loader, ported: the merge written down.
- `engine_oracle.py`, `engine_oracle.ps1` the engine check (`--break` calibrates it).
