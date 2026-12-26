# Global Resources — the campaign-wide state layer (quick reference)

## C. The kit's allocation bands (governed by the campaign registry)

| Namespace | Band | Defined at | Alloc scope TODAY | Persistence |
|---|---|---|---|---|
| Event once-flags | 14664+ (single-field; `flags.AUTO_EVENT_BASE`) | `content/event.py` | single-field default (skips the project's authored flags); campaign → per-member block via `build._FlagAlloc` | GLOB / save |
| Cutscene once-flags | 14704+ (single-field; `flags.AUTO_CUTSCENE_BASE`) | `content/cutscene.py` | single-field default (authored-flag skip); campaign → member `base+0` | GLOB / save |
| Choice gate flags | 14744+ (single-field; `flags.AUTO_CHOICE_BASE`) | `content/choice.py` | single-field default (authored-flag skip); campaign → member `base+32..` | GLOB / save |
| on_entry once-flags | 14784+ (single-field; `flags.AUTO_ONENTRY_BASE`) | `content/onentry.py` | single-field default (authored-flag skip); campaign → explicit `flag` required | GLOB / save |
| [ate] availability flag | 14824+ (single-field; `flags.AUTO_ATE_BASE`) | `content/ate.py` | single-field default (authored-flag skip); campaign → explicit `flag` required | GLOB / save |
| Campaign flags | **8712–14663** (from `FIRST_SAFE_FLAG`), in blocks of 16, one or more per room | `campaign.py` (`free_flag_blocks`) | a number in the room's row (`[[field]] flags = N`), which the kit writes when it adds the room; lint-bounded. In older files, whose rows say none: `flag_base+i*K`, and a story file gives each campaign a window of its own (`journey._flag_windows`) | GLOB / save |
| Story start marker | bit 8608 (byte 1076) | `flags.py` (`JOURNEY_START_FLAG`) | one fixed bit: this save has been in a hub, or in the first room of a story whose card names no `start_flag` of its own | GLOB / save |
| What a hub remembers of its stories | byte 1832 and, below it, 14 bytes for the hub and 14 per story (at most 52) | `home.py` (`Record`) | only in a `journeys.toml` with stories that have a card. Which 14 bytes are a story's: `save = N` in its row, and in older files the place of the row. No room of these stories may have a flag there | GLOB / save |
| A hub's own things for each story | saved lists 8600000–16600001 of `gScriptVector`: whose things the player carries, home's, and one of 621 numbers per story | `things.py` (`OWNER`, `shelf_of`) | only with `[hub] own_things`. Which list is a story's: from its `id`. No behavior table may have such an `id` | save (Memoria's own save file) |
| Persistent tables | saved lists 6000000–6999999, and their guards 1000000 higher | `content/behavior.py` (`PERSIST_TID_LO`) | by hand: `id = N` | save (Memoria's own save file) |
| Scratch of `[[qte]]`, `[[numeric_input]]` and the trade of a hub's things | bytes 2018–2031 | `flags.py` (`QTE_SCRATCH_FLOOR`) | written anew by each of them when it starts, and only one runs at a time | none needed |
| Choice mask scratch | byte 2040 (bits 16320+) | `content/region.py` (`MASK_SCRATCH_IDX`) | campaign-global | GLOB / save |
| Field ids | 10–3100 real (locked) · 4000–9899 content, except 9000–9012 · 30000–32767 scratch | `pack.py` | per-mod hash block; `id_base+i` in campaign | static reg |
| Battles (`scene_id`) | 0–964 real · your own: the bands of the field ids, and no number that a field has | `campaignbattles.py` (`free_number`) | a campaign's new battle: the second half of its block of ids; else by hand | static reg |
| Battle maps (`BBG_B<n>`) | 1–177 real · 178–999 your own | `campaignbattles.py` (`free_map`), `battle/build.py` (`_REAL_BBG_MAX`) | a campaign's new battle: by the names of the campaign and the battle; else by hand | file name |
| Songs | 0–136 real · 1000+ added by hand (`audio-import --new-song`) · a room's own (`[music] file`): its field id, or 10000 + the id for a real field's | `sound.py` (`room_song`, `MINT_ID_BASE`) | by the room; by hand the first free one in that mod folder | static reg: the game reads ONE list, that of the highest folder that has one, so a deploy writes every mod's songs into it |
| Models (`[[mint]] id`) | 0–5511 real · 6000–32767 your own | `models/mint.py` (`MINT_BAND_START`) | by hand; the checks compare the numbers and names of all campaigns of a hub | static reg |
| Text block (mesId) | default = the field's own id (a fork keeps its donor's block) | `build.py` (`default_text_block`) | per-field, auto-registered | static reg |
| Text blocks of a story's campaigns | the rooms' own ids; rooms of one campaign on one block share the lowest | `campaign.py` (`_own_text_blocks`) | assigned at build, whatever the rooms' files say | static reg |
| TXID (per line) | 500+ | `content/text.py:23` | per-field, `base+i` | static reg |
| Worldmap locations | 9000–9012 (engine-reserved) | `eventscan.py:27` | not allocatable | engine |
| The ending | field id 16000 (engine-reserved: a warp to it plays the ending) | `pack.py` (`ENDING_ID`) | not allocatable | engine |
| Models / anims / items | fixed engine tables | `_modeldb.py`/`_animdb.py`/`_itemdb.py` | read-only | engine |

Band notes:

- **Why `FIRST_SAFE_FLAG` = 8712:** everything below it is written by ordinary play — bits
  8192–8367 are stock Mognet mailbox slot bytes, 8376–8511 the Mognet GIVE/READ lock tables, and
  8512–8711 the read-mail payload bytes (whole-byte-written at any real moogle) — so a kit flag
  there corrupts real letter state; 8712 (byte 1089) is the first clear bit. The one gap in that run,
  bits 8592–8631, is the kit's own: the outpost word (8592–8607) and the story start marker (8608).
- **Campaign flags:** each member has blocks of its own (within them cutscene `+0`, events `+1..+31`, choices from
  `+32`), so two members' auto-allocated once-flags can never share a bit; `lint_campaign` errors on any member
  block or explicit flag inside the Mognet band 8376–8711, on two rows with the same flags, and on a member block
  that crosses the kit-standing floor (bit 14664, `flags.KIT_STANDING_FLOOR`), where the kit's own bands begin. Which
  flags a room has is written in its row and never changes by itself. For a new room the kit takes flags that no
  campaign near it has: in the same `journeys.toml`, or in a folder beside it. It starts looking where the
  campaign's name says (`flags.start_for`), so campaigns made apart rarely have the same.
- **What a hub remembers:** for each story the room, the entrance, the party, the story point and the outpost, whether
  it is under way or finished, and one byte that tells it from a story of another hub (`home.mark_of`, from the story's
  `id`). It lies at the top of the campaigns' lane, so a file with such stories has fewer numbers left for its
  campaigns: 5,720 with one story, 5,496 with three, 4,712 with ten. Without such stories the whole lane belongs to
  the campaigns: 5,952 numbers, [8712, 14664).
- **Named cross-field flags:** a gate one field sets and another reads goes through the campaign
  `[[flag]]` table (`{name, index}`), which resolves the name to one campaign-wide index — the
  only safe cross-field gate; the index of a shared/named flag lies in [8712, 14664) and in no
  member's block (lint asserts it, and names a free one).
- **Single-field auto bands (14664–14863, five lanes of 40 bits):** the bottom of the kit-standing
  lane, above everything a campaign may have and below the behavior compiler's bands; the allocator
  skips any index the project
  references explicitly (`flags.collect_safe_flag_indices`), so a defaulted once-flag never
  aliases an authored story flag in the same build.
- **Field ids:** must be globally distinct across *every installed mod folder*, not just within
  one campaign — the launch registries (§B below) are one merged dict; `ff9mapkit lint-campaign`
  validates the band and distinctness, flags dangling `[[edge]]`/`[[seam]]` rows and duplicate
  member names, and checks that every cross-field `requires_flag` has a producer (else the gate
  is permanently locked).

### Var-class token bytes (for raw-byte scanning) — `content/region.py:40-49`
`GLOB_BOOL=0xC4` (persistent) · `MAP_BOOL=0xC5` (transient) · `GLOB_UINT8=0xD5` (transient) ·
`GLOB_INT16=0xD8` (arrival-entrance var, idx 2) · `MAP_INT16=0xD9` · `GLOB_UINT16=0xDC` (choice mask).
Long-index form: `class|0x20` (e.g. `0xE4`) + 2-byte LE — why the high safe-band indices work.

---

> **Why this exists:** field authoring has two layers — **Scenes** (`field.toml`: camera/walkmesh/art)
> and **Scripts** (`.eb` logic). The third is **Resources** — the shared id/flag namespaces
> that fields reference *by number* and that must be allocated coherently across a whole campaign.
> This file is the map of that layer. Grounded against the live Memoria source + the kit code
> (citations inline). Companion to `CAMPAIGN_IMPORT.md` (the import-chain/build-all design).

---

## The one-paragraph mental model

FF9 global state splits three ways. **(A)** Two save-persistent blobs: `gEventGlobal` (the 2048-byte
story-flag heap) and `FF9StateGlobal` (player roster/items/gil/party/map-position). **(B)** Static
registries merged from every mod folder at launch (`EventDB`/`SceneData`/`MapModel`) — never saved,
which is *why ids must be globally distinct across folders*. **(C)** The kit's own allocation bands
(flag/id/text namespaces) — single-field builds use the fixed per-field default bands, while a
**campaign-wide allocation registry** owns (C): per-member flag blocks (`build._FlagAlloc`), shared
named flags (the `[[flag]]` table), and id/flag-collision lint (`campaign.lint_campaign`). That's the
"Resource" layer.

---

## A. Save-persistent runtime state (the actual global variables)

Only TWO mutable blobs survive a save. Everything per-field is session-transient (wiped on field load).

### A1. `gEventGlobal` — the story-flag heap
- `EventState.gEventGlobal = Byte[2048]` — `Memoria/Assembly-CSharp/Global/Event/EventState.cs:10`.
- Base64'd into the save JSON under `"gEventGlobal"` — `JsonParser.cs:579` (read `:521`). **SAVE-persistent.**
- Bit-indexed: `byte = N>>3`, `bit = N&7` — `EBin.cs:1845`.
- **It is a SHARED namespace, not "your flags":** ScenarioCounter = bytes [0..1] (FF9 master story int),
  second counter [2..3], navi/worldmap cursors 92–102 (`ff9.cs:2315`; WorldConfiguration reads [101]/[102]).
  Kit flags deliberately sit HIGH (the safe band 8712+) + choice scratch at byte 2040 to clear all of it.

### A2. `FF9StateGlobal` (`FF9StateSystem.Common.FF9`) — player data
- `Global/ff9/State/FF9StateGlobal.cs:8`. The kit barely touches this today. Major tables:
  - `player: Dictionary<CharacterId,PLAYER>` — roster, stats, equip, abilities (`:938`)
  - `party: PARTY_DATA` → `member: PLAYER[4]` + `gil: UInt32` (`:939`)
  - `item: List<FF9ITEM>` + `rare_item_obtained/used` key-items (`:974-976`)
  - `fldMapNo / wldMapNo / fldLocNo / wldLocNo` — **saved map position** (`:905-955`); this is what
    Save→Continue-inside-a-custom-field round-trips (CAMPAIGN_IMPORT §7 test #2).

### Session-only (NOT saved — don't treat as cross-field state)
- `EventContext.mapvar = Byte[80]` (`EventContext.cs:9,113`; `cMapVarN=80` at `EventEngine.Static.cs:14`) — **wiped every field load.**
- Var sources (`EBin.VariableSource`, `EBin.cs:2550`): `Global=0` → gEventGlobal (persistent),
  `Map=1` → mapvar (transient 80B), `Instance=2` → per-object. Selection: `EBin.cs:1617`.
  ⚠ **HW naming is INVERTED** (HW "GlobBool" = engine Map = transient). A high index in MAP space is
  out-of-bounds past 80B → hard crash. **Use GLOB for anything cross-field or once-ever.**

---

## B. Static registries — merged at launch, never saved

Process-global `static` dicts, rebuilt from every mod folder's DictionaryPatch at launch.
**This is the cross-folder id-collision rule**: same id in two folders = one key clobbered. The very same room in both
(same id, same name) is no collision: the higher folder registers it last, and its files are found first.

- `FF9DBAll.EventDB` — field id → `EVT_*` script (`FF9DBAll.Events.cs:7`); `FieldScene` line writes it (`DataPatchers.cs:380`).
- `FF9BattleDB.SceneData` — `BSC_*` ↔ battle scene id; `MapModel` — scene → `BBG_*` (`DataPatchers.cs:413`).
- Text/MES blocks — the `text_block` (default: the field's own id) + per-line TXID namespace.
