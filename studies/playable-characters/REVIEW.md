# Custom playable characters: are we too restrictive?

Review of the `[[playable]]` arc (the 13th-character pillar). Question from the owner: other mods seem to
add many more characters; are our limits real, or just caution?

Every engine claim below was read from the Memoria clone at `c716e1fa` (v2026.11.09, the current base).
Nothing here is in-game proven unless it says so. Paths are under `C:\gd\FFIX\Memoria\Assembly-CSharp\`.

## Verdict

Yes, we are too restrictive, in two different ways.

1. **The numbers are ours, not the engine's.** The kit allows 4 custom characters, 7 minted commands and
   32 custom abilities, shared by every custom character in the mod. The engine allows about 52 characters,
   effectively unlimited commands and a few hundred more abilities. Our caps were chosen as "keep the band
   tight while only id 12 was proven". Id 13 has since been proven in-game, and nothing in the engine treats
   id 14 or 40 differently from 13.
2. **A custom character can do less than a canon one.** Two gaps matter more than the count:
   it cannot equip any gear beyond what it starts with, and the stock story drops it from the party-swap
   list the first time a real field rebuilds the roster. The biggest character mod (14 new ids, same
   technique as ours) fixes the first with `ItemEquipPatch` and avoids the second by skipping story
   recruitment altogether. See "How other mods compare".

## The limits, kit versus engine

| What | Kit today | Engine ceiling | Why the engine allows it |
|---|---|---|---|
| Custom `CharacterId` | 12-15 (4) | 12-63 (52) with their own equipment; up to 254 otherwise | `CharacterId : int`, `NONE = 255` (`Memoria/Data/Characters/CharacterId.cs`). The roster is a `Dictionary<CharacterId,PLAYER>`; battle stores `(Int32)p.info.slot_no` (`Global/btl_init.cs:367`); the save's Memoria block writes `slot_no` as Int32 (`Global/JsonParser.cs:848`). The equip mask is `1ul << id` for id 12+ (`Global/ff9feqp.cs:11`), so 64 and up wrap onto a canon character's bit. |
| Custom ability preset (own menu + learn list) | 20-23, one per character | up to 254 | The save writes `menu_type` as a Byte (`JsonParser.cs:853`); CommandSets is a dictionary with a 0-19 floor (`Memoria/Database/CharacterCommands.cs:61`). |
| Minted battle commands (whole mod) | 7: ids 46, 35-40 | effectively unlimited: ids 100+ | The loader rejects only 48-99 (`CharacterCommands.cs:34`); `BattleCommandId.BoundaryUpperCheck = 99` is documented as the delimiter above which `Commands.csv` may define commands again, and `btl_cmd.cs` treats every id above 99 like a player command. Names are keyed by `[TXID=]`, which the kit already writes. |
| Custom active abilities (whole mod) | 32: ids 192-223 | 192-383 in the same pool, more beyond | `ff9abil.cs:316-360`: each 256-id pool is 192 active + 64 support, so `BattleAbilityId` 192-383 all decode as active abilities in pool 1, the same pool 192 already uses. |
| Command `[code=...]` features (`>CMD`) | 0-99 | any id | `BattleCommandHelper.cs:201` is an uncapped dictionary. The comment in `battle/abilityfeatures.py` ("above 99 there's no slot") is wrong. |
| Custom statuses | 33-63 | 33-63 | Real: statuses are bits of a 64-bit mask. Keep. |
| Party-select screen | n/a | scales | `Global/PartySettingUI.cs` pages the bench 4 per floor (`4 * currentFloor + i`). |

The shared pools bite before the character cap does. `tests/test_playable.py:276` asserts that four
characters each minting both command slots (8) overflows the 7-slot band, so even today's 4-character
limit can't give every character two unique commands.

## Real gaps (not caps)

**1. Equipment: a custom character can't equip anything new.** Stock `Items.csv` stores "who can equip
this" as 12 fixed per-character columns, so no item ever carries bit 12+. The Equip screen lists an item
only if `(itemData.equip & characterMask) != 0` (`Global/ff9feqp.cs:81-89`). The character keeps the
borrow's starting set (`FF9Play_SetDefEquips`) but the Equip and shop screens offer it nothing.
`[[item]] equippable_by` only knows the 12 canon names (`content/itemdata.py:154`). The README's
in-game check only confirmed the Equip screen *renders*.
Memoria's own fix is DLL-free: `Data/Items/ItemEquipPatch.txt` ("define equipability per character
instead of per item", `Memoria/Assets/Text/DataResources.cs:45`), applied from every mod folder,
cumulative, and it accepts a numeric id: `12 Add 1 2 3`. The kit never writes it.

**2. The stock story drops a custom character from the bench.** `SetPartyReserve` (0xB4,
`Global/Event/Engine/EventEngine.DoEventCode.cs:2796`) clears `party` on **every** PLAYER and re-adds
only the ids whose bit is in the mask. 111 stock field scripts call it 274 times, always as
`SetPartyReserve(Setting_PartyReserve)` right after setting that variable to a constant (255, 15, 103,
1036 ...), none of which reaches bit 12 (0x1000). An active custom member stays in its slot, but once
swapped out it no longer appears in any later Party menu. The kit only warns when the *same* field's
`Main_Init` does this (`build.py:7085`). This matters as soon as a custom character travels through
real story fields, which is where the narrative-state work is heading.
No DLL-free fix covers stock fields. An engine patch would: in 0xB4, leave `party` alone for ids 12+
unless the mask names them (the stock masks never can).

**3. Rename screen.** `NameSettingUI.cs:35,149` treat `id >= 12` as "reseed with the current name of
id - 12", so ids 12-23 rename a canon character and 24+ rename another custom one. Already a documented
caveat; the kit never opens it for a custom id. A two-line engine patch fixes it if a renameable custom
character is wanted.

**4. Minor.** Memoria's party-menu hack `[Hacks] AllCharactersAvailable >= 1` does list custom
characters (`PartySettingUI.cs:532`), contrary to the memory note, which is about opcode 0xDC only.

## Recommended changes, in order

**Status:** 1 and 2 are DONE on branch `claude/character-arc-review-2e134c` (kit only, offline tests green with
templates extracted). **1 is in-game proven by the harness** (bench 30990, `bench/oddjobs_check.py`, 12/12):
characters at ids 26, 40 and 63 joined a real battle by name, their minted commands 36-40 and **100** were on
their menus, all 30 custom spells were listed, and Kestrel (63) cast ability **224** through command 100 and paid
its MP, with no engine exception. Building the bench also caught one more copy of the old band: `deploy_field`
copied learn files only for presets 20-23 (fixed, tested). 2 (equipment) and the portraits still need a human
look at the Equip and party menus. **3 is DONE and in-game proven: engine patch s171**
(`memoria-patches/s171-party-reserve-keeps-custom.patch`). It also fixes a second defect the widening exposed:
`1 << id` wraps at 32, so ids 32-43 read a canon character's bit in both the reset and the Party menu's lock list.
The proof (`bench/benchcheck.py` via `bench/benchcheck_run.py`): Kestrel (63) is taken out of the active four in
room 30991, then stock field 359 runs `SetPartyReserve(15)` at load. On s171 the bench afterwards holds Vivi, Garnet
and Kestrel, and a second reset counts the same three custom members (10/10). On the engine just before s171 the
same run leaves Vivi and Garnet only (9/9, the control). The bench grid publishes no cursor label, so
`bench/bench_cells.py` reads its 8 cells from the screenshot (Kestrel's portrait scores 8 against his own art,
every other portrait 63 or more). The owner's install runs `AllCharactersAvailable = 1`, under which the Party menu
lists every character whatever its flag, so the runs go through an instance root with the hack off. 4 is open.
**A follow-up beyond this review is DONE and in-game proven: engine patch s172** (`[[playable]] available_when`).
Once s171 kept custom characters through the resets, nothing could take one off the bench, and `partyadd` with a full
party fails silently, so a story could not send a character away or bring one in. s172 hands the bench place to a
story flag, listed in `Data/Characters/BenchFlags.txt`, and applies it at field load, after `SetPartyReserve`, and
when the Party menu or a shop opens. The proof (`bench/benchflags.py` via `bench/benchcheck_run.py on|off s172`):
in room 30992 Grumbol (40, flag clear) is off the bench and Kestrel (no flag) on it; setting the flags puts Grumbol
and the never-recruited Iviv (12) on it without leaving the room; all three survive stock 359's reset; clearing
Grumbol's flag takes him off again (30/30). On the s171 engine the same run leaves Grumbol on the bench throughout
and never shows Iviv (27/27, the control). **The shop path is in-game proven too** (`bench/shopcheck.py` via
`benchcheck_run.py on shop`, 27/27): room 30994 is 30992's party with a merchant opening stock shop 0 (Dali's weapon
shop), whose avatar row shows one portrait per character on the bench. Flags flipped from the harness inside the room,
with no field load and no Party menu between flip and shop: Grumbol off, then on with Iviv, then off again, and s172
logs all four changes as `shop:`, the only site that ran. The reader (`bench/shop_cells.py`) uses normalised
correlation, because the shop dims the avatar of anyone who cannot equip the highlighted item: own art 0.993+, any
other 0.30 or less, calibrated on a first run and judged on a second. No s171 control here: that engine has no flags,
so the same reader seeing Grumbol absent, present and absent in one run is the control.
**A co-op guest is in-game proven too** (`bench/benchcoop_duo.py` via `tools/harness/duo.py ... --root-ini
Hacks.AllCharactersAvailable=0`, two real games paired on 30994, 20/20). From the engine source first: the story mirror
copies the host's whole `gEventGlobal` onto the guest at each field load (bar the co-op cells 2032-2041), so the guest's
OWN s172 reads the host's flags; the guest menu (s168) seats only the host's active four and fingerprints every
character's `info.party` at the seat and at the restore. In game: the host sets Grumbol's flag and the guest's s172
puts him on the guest's bench on the same field load as the host's (the mirror applies before the sync); the guest's
menu seats the host's Zidane and Pell (custom, preset 34, his own portrait; shot read) and its Cancel restores with
fp_after == fp_before; with the flag cleared, the host's warp force-closes the guest's seated Equip (closes.leave +1,
fp equal) and the guest's `restored at the door` line comes before its s172 `left` line, so s172 never wrote the guest's
bench while the host's party was seated; no alarm line, no exception in either game. The first run's one red was the
scenario's (its log mark came after the pairing's own reloads, where the baseline change lands); fixed and rerun.
Not covered: the other forced closes (to the world map, into a battle, to the title, the session's end), which the
`leave` close stands for here.
**Save and reload at high ids is in-game proven** (`bench/savecheck.py`, two launches via `benchcheck_run.py on
save-write|save-read`, 16/16 + 20/20). After a won battle (5 EXP each, AP on custom abilities up to 241) with Pell
active and Grumbol, Kestrel and Iviv benched, the autosave holds all four ids with their presets 20/34/48/71. A fresh
process Continues into it (a random nonce byte proves which save loaded), and the autosave written from memory on
that load matches the saved one field for field: level, EXP, HP/MP, preset, bench flag, gear and every AP entry. The
Party menu shows the same bench, and Pell fights with his saved HP/MP, his minted commands and all ten spells, and
casts one. Characters ride the Memoria extra file (`SavedData_ww_Memoria_*.dat`, `40000_Common.players`).
**4 (rename) is DONE with no engine patch**, and gap 3 above was half wrong. Stock's renamer (Daguerreo, field 2800)
sends `Menu(1, 12 + id)`, and `12 + a custom id` (24-75, which no stock script sends) already renames the right
character: only a RAW custom id renames someone else. What was broken is what the screen shows, looked up per id
with nothing past 11: a black background (so its dark name field and Confirm vanish) and the raw key
`CharacterProfile26` for a profile. Both come from mod folders: a loose `FF9_Data/EmbeddedAsset/UI/Sprites/name<id>`
and a `CharacterProfile<id>` line in `StreamingAssets/Data/Text/LocalizationPatch.txt`, proven by hand in game before
the kit wrote them. The kit now has a choice row `rename` (the stock bytes, checked against all eight of Daguerreo's
calls) and `[[playable]] profile` / `rename_art`, with a default background composed from the portrait
(`bench/renamecheck.py`, 19/19, the screen shots read by eye). The harness cannot type, so the owner closed the
last step by hand: on a fresh New Game, warped to 30993, renamed Pell, and the Renamer's next screen opened on the
new name (owner-confirmed).

1. **Kit only, no DLL:** raise the character band to 12-63 and the preset band with it (20-71); extend
   minted commands past the 7 low ids into 100+ (keep 46, 35-40 first so existing builds stay
   byte-identical); widen custom abilities to 192-383; fix `_CMD_MAX`. Update `content/party.py`, the
   skill's id-band table and the memory note.
2. **Kit only, no DLL:** emit `ItemEquipPatch.txt` so a custom character equips what its `borrow` can by
   default, and let `equippable_by` name custom characters. Needs deploy and revert plumbing.
3. **Engine patch (next free number s171):** make 0xB4 preserve custom ids. Needs a build via
   `tools/build_memoria.py` and an in-game check through a stock field that calls `SetPartyReserve`.
4. Optional engine patch: the rename-screen boundary.

What each needs in-game: (1) one bench with several characters, including one at a high id such as 40,
two minted commands each, and a custom ability above 223; (2) open Equip on the custom character and
equip a borrow-legal weapon; (3) walk a custom member through a stock field with a party change.

## How other mods compare

The mod with "many characters" is the **Playable Character Pack** (Tirlititi / WarpedEdge, 1.7.0,
`github.com/WarpedEdge/ffix-mod-projects`). It uses **the same technique as ours**: `CharacterParameters.csv`
rows plus `CharacterDefaultName` for **14 new ids, 12-25** (Kuja, Mikoto, Lani, ...). A beta FFVII pack in
the same repo uses id 50. Memoria's author added the dictionary roster in 2022 alongside that pack, so ids
past 15 are exercised by a shipping mod. This confirms the cap of 4 is ours alone.

What the Pack does that we don't: every character ships an **`ItemEquipPatch`** (gap 1 above) and its
abilities come from a mod scripts DLL. What it does *not* do: no story recruitment and no field presence.
Its `Memoria.ini` sets `AllCharactersAvailable = 1`, so all 14 sit on the bench from the start and join
through the party menu. That hack lists every PLAYER whatever its `party` flag, which is exactly why the
Pack never hits gap 2. We recruit through real `.eb` scripts in story fields, so we do.

The other "add a character" mods are thinner: Beatrix Mod, Alternate Fantasy and Playable Tantalus make
the existing guest slots 8-11 permanent; Play as Kuja, Play As Ozma and Doppelgängers swap models into
existing slots. Their counts look high only because a reskin has no new id to run out of.

Two consequences for us:
- **Compatibility:** our default id 12 collides with the Pack's 12-25. Installed together, the higher
  folder's `CharacterParameters` row wins and the two characters merge. Worth a lint note, or a default
  start above 25 once the band is wider.
- **Same engine ceiling:** independent research reached the same limit from the equip mask, ids 12-63.

Sources: the Pack's published CSV and DictionaryPatch, the Memoria mod catalog
(`Albeoris/Memoria`, branch `mod-catalog`, `MemoriaCatalog.xml`), and its Steam discussion thread.
Nexus pages returned 403, so the Tantalus details come from the catalog only.
