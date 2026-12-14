# `fork-report` — will this field fork faithfully?

The north star is fork **fidelity**: *fork a real field → does it play identically?* (see
[FORK_FIDELITY](FORK_FIDELITY.md)). `fork-report` answers that **before you fork** — offline, reading the
field's compiled `.eb`, no game running. It tells you what a fork will and won't reproduce, and how to
assert the right story beat.

```
ff9mapkit fork-report 354          # by field id
ff9mapkit fork-report dl_shp       # by FBG-name substring (see `list-fields`)
```

> A bare number here is a **field id** — and so is a bare number to `import` (the two are at parity by design, so
> `import 354` forks the **same** field `fork-report 354` describes). The report's **Suggested authoring** line
> still spells out the `import` command with the field's full **FBG name** for robustness — copy that to fork the
> exact field you reported on.

It's also a one-click **Preview fidelity** button on the Workspace's **Fields ▸ Import** tab: type/Find a field, hit **Preview fidelity**, read the verdict, then import.

## What it reports

**Roster** and **Interaction** are the two *independent* axes (a fork can render the right cast yet lose
its interactions, or vice-versa, so the two are reported separately); everything after them is an
"also reported" list:

- **Roster fidelity** — how many persistent objects a fork carries, how many are **directors** (a
  `Field()`-warp / phase-switch in their LOOP = a cutscene actor carried as an NPC, the rotating-cast /
  stacked-spawn failure mode), and whether content **rotates by story beat** (many ScenarioCounter gates).
- **Interaction fidelity** — per carried NPC, whether its talk handler **ports**: `clean` = fully
  interactive on the fork, `init_only` = renders but its talk is dropped (re-author it), `refuse` = a stub.
- **Dialogue** (the TEXT axis, orthogonal to interaction) — how many carried NPCs **speak** (a tag-3 talk
  window) and how many lines. Their words render **wrong** unless the fork carries the text, so the report
  flags it before you fork: ship with `--carry-text` (remaps the windows) or `--verbatim` (ships the whole
  donor `.mes`). This is the preview of the build-side lint (FORK_FIDELITY.md #5).
- **Items / treasure** — the item/gil grants + shops the field's `.eb` performs (`AddItem` / `AddGil` /
  `Menu(2, id)`). These live **wholly in the `.eb`**, so a `--verbatim` fork RUNS them (carries them
  byte-identically), but a plain/synthesize fork has **no item scanner**, so it **DROPS** every treasure +
  shop. A shop's stock is also **parasitic on the base `ShopItems.csv`** (a fork can't change the inventory).
  Item ids are pool-encoded (`id % 1000`: 0-255 regular, 256-511 key item, 512-611 card, ≥612 inert); a plain
  0-255 regular item is named, the rest are classified but unnamed (the kit catalogs only the regular space).
  Counts are **per-grant maxes, not summed** across the field's mutually-exclusive story branches.

Plus: the controlled **Player** character(s), what a verbatim fork does to your **Party** and, on a separate
**Party need** line, the cast the field **gates scenes on** (`B_PARTYCHK`) — a fork boots with your *current*
save party, so seed `[party]` to that beat's cast or the gated scene (e.g. the Ice Cavern melting-wall scenes,
which need Vivi) silently won't fire; **story-gated doors**, the ScenarioCounter **beats the field gates
content on**, a suggested `[startup] scenario` (the earliest gate — its natural "home" beat); a **Story
writes** line — the meaningful `gEventGlobal` flags this field *advances* (once-events / worldmap unlocks),
noise-filtered (the static chest-opened dispatch block and the byte-23 handshake are excluded) and region-
labeled: run `fork-report` on a **predecessor** field to see which `[startup]` flags a downstream fork should
seed (a `--verbatim` fork RUNS these; a synth fork drops them); and the `import` recipe.

Each of these lines appears only when it applies:

- **Arrival** — the field places the player at more than one spot, one per entrance (FORK_FIDELITY #9). A
  `--verbatim` fork ships the real table; a non-verbatim import writes `[[player.arrival]]` rows for the
  entrances it can attribute, and a single `[player] spawn` otherwise.
- **Camera** — a close / medium / wide feel from the field camera's FOV and pitch (needs the install).
- **Entry settle** — a scrolling camera: a synth fork may show the camera easing onto the spawn on warp-in, so
  keep the `[camera] entry_settle = "auto"` line the import writes (a `--verbatim` fork doesn't need it).
- **Area title** — the field shows an area-title card: donor identity, kept on `--verbatim`, auto-hidden on a
  synth or BG-borrow fork.
- **Lost on mint** — engine behaviors keyed on the real field id (walkmesh hotfixes, narrow-map letterbox,
  Chocobo dig HUD, intro FMV, ATE achievement, per-actor tweaks), each marked when the fork-gate engine or the kit
  reproduces it; the rest need a fork in place. See [FORK_FIDELITY](FORK_FIDELITY.md) ("The carry decision").
- **Roster by beat** — when the cast varies by story beat: which carried NPCs the field spawns at each
  ScenarioCounter beat (a director marked `*`), so you can pick the `[startup] scenario` whose cast you want
  (approximate; confirm in-game).

## The verdict

- **CLEAN static-roster** — a native fork renders the cast faithfully (the simple NPCs stay interactive;
  re-author the rest). The good case.
- **STORY-EVENT field** — a fork is a high-fidelity *diorama*, not a faithful slice: rotating cast and/or
  cutscene-director objects. Pick a beat with `[startup] scenario` and expect to re-author interactions.

## Example

`ff9mapkit fork-report 354` (abridged: the Arrival line, the Story writes line, eight of the twelve Roster-by-beat
rows, the three advisory notes under the verdict and the tail of each long line are cut, marked `...`):

```
fork-report: fbg_n06_vgdl_map103_dl_shp_0  (field 354, EVT_DALI_V_DL_SHP)

  Player        : 2 PCs: Zidane, Garnet  [MULTI-PC; likely Zidane party-leader]  (swap: 26 gesture(s) glitch)
  Camera        : close (FOV 15.4 deg, pitch 34.3 deg)
  Lost on mint  : engine behavior(s) keyed on the real field id a fork loses on a custom id (fork IN-PLACE to keep, unless noted reproduced):
      - narrow-map letterbox: real width 320 < widescreen -- reproduced by the engine fork-donor remap on a fork that records its donor ...
      - ATE achievement: this location (fldLocNo 47) has an ATE-seen trophy (EMinigame.MappingATEID), keyed on fldLocNo alone ...
  Roster        : 5 carried object(s) (4 NPC, 1 prop) - 1 director(s)  -> STORY-EVENT
  Interactions  : 4 fully interactive, 0 render-only, 1 stub  (faithful carry = --graft-player-funcs --carry-text)
  Dialogue      : 4 NPC(s) speak 19 line(s) -- --carry-text (or --verbatim) ships them; else they render WRONG text (lint #5)
  Story gating  : 0 gated door(s); ScenarioCounter gates at 2600 (Dali), 2610 (Dali), ... 11090 (Pandemonium)
  Home beat     : suggested [startup] scenario = 2600 "Dali" (the earliest gate -- adjust to the beat you're forking)
  Roster by beat: which carried NPCs/actors the director spawns at each beat (set [startup] scenario to one):
           0  ?                   : NPC_F0_DAC, NPC_F0_DAF*  <- scenario-zero baseline
        2600  Dali                : NPC_F0_DAC, NPC_F0_DAF*
        ...
        6990  Iifa Tree           : NPC_F0_DAF*, NPC_F0_DAW
       11090  Pandemonium         : NPC_F2_HUF, NPC_F1_HUM
      (approximate -- a guide, confirm in-game: flag-gated content is assumed present; compound/looping ScenarioCounter logic is run once)
      (* = a director; its OWN model may further vary by beat inside its loop -- not traced)
  Party need    : gates scene(s) on Zidane in the party -- a fork boots with your CURRENT save party, ...
  Items         : opens shop(s) #0  (--verbatim carries these; a plain/synthesize fork DROPS them; shop stock = base ShopItems.csv)

  Verdict: a STORY-EVENT field -- a fork is a high-fidelity diorama, not a faithful slice (rotating cast / cutscene actors); 4 of 4 NPC(s) keep their interactions. Recommended: --verbatim (carries story-gated cast/logic, party-gated scenes, item/shop grants...) + a [startup] beat (else it boots scenario-zero) + a [party] seed for the beat's cast (it gates scenes on party membership).

  Suggested authoring:
    ff9mapkit import fbg_n06_vgdl_map103_dl_shp_0 --native --graft-player-funcs --carry-text
    [startup]
    scenario = 2600   # Dali
```

The real Dali Weapon Shop gates content across 11 story beats (Dali → Pandemonium) and carries a cutscene
director — exactly the "rotating shop" that forks into a stacked-NPC mess; the Roster-by-beat rows show the cast
the director spawns at each beat. Daguerreo 2F, by contrast, reports a CLEAN static-roster.

## `--explain` — decode the cast's interactions into readable English

`fork-report <field> --explain` traces every carried NPC's **tag-3 talk routine** into plain steps — the real
`.mes` dialogue + items/gil/menus + the funcs it `RunScript`s — and **inlines** those funcs (the Main_Init
shared logic at `uid 0`, the player sequences at `uid 250`/a player entry, a sibling object) so a multi-NPC
sidequest reads as one quest. Each NPC is tagged `[interactive]` or `[render-only -- <why>]`.

Its real value is showing **why a render-only NPC is render-only**: you SEE that its talk routine *is* the
field's own quest logic (shared dialogue branches / a scripted player walk / an item-card economy), not a
graftable gesture — so the fix is **`--verbatim`** (which carries it byte-for-byte), not a graft. This is the
shipped conclusion of the **#14 talk-handler-closure investigation** (proven infeasible by a verified census:
of 55 render-only NPCs across 36 fields, 0 are blocked only by a graftable gesture — every one depends on the
field's own logic). Read the quest, decide per-field. Needs the install for the dialogue text (degrades to
`<line N>` placeholders without it); the structure is `.eb`-only.

## `--trace` — what the field's scripts actually wrote

The **Story writes** line is static: the flags the field's script *can* set. `--trace` adds what a real walk *did*
write, read from the **story-write trace**: one row per `gEventGlobal` store, joined to the instruction that made
it (`ff9mapkit story-trace`, [studies/story-trace/PLAN.md](../../studies/story-trace/PLAN.md)). Traces come from an
engine with memoria-patch **s88** (the dev engine; not yet in a shipped engine bundle), recorded by the in-game test
harness between `storytrace 1` and `storytrace 0`. Each harness run dir holds its `story.jsonl`.

```
ff9mapkit fork-report 351 --trace S1 S2 S3                                   # the stock walk alone
ff9mapkit fork-report 351 --trace S1 S2 S3 --fork-trace F1 F2 F3 --member 30842=351,30843=312,...
```

- **The stock walk alone** (`--trace`): every story write the stock runs made **in this field**, each with the
  instruction it joined to and in how many runs (`3/3`), first written first. The static candidates are split
  three ways:
  - Those this field's own script wrote on these walks, each with the value it left and in how many runs
    (`2102 := 0` is a clear, not the set the static line might suggest).
  - Those the walks never ran. That is no evidence either way: the walk never triggered them.
  - The traced writes no candidate lists: byte/word stores, the side-state latches the static axis drops,
    stores its pattern misses, and a C#, battle or world writer while in this field.
- **Against a fork** (`--fork-trace`): the **set difference cut to this field**. It lists the keys whose donor is
  this field:
  - **STOCK ONLY:** no fork run made that store here. When the fork wrote the same value elsewhere in the field
    (its prepend, or a function that no longer aligns), the line says where.
  - **FORK ONLY:** a negative offset is the kit's own `[startup]` prepend. A seed store that clobbered a
    neighbour byte in the member it ran in first is flagged in every member's share.
  - **UNSTABLE**, the **seams** out of this field's member or through the real field, **REACHED ONLY ACROSS A
    SEAM**, **NEIGHBOUR-BYTE CLOBBERS**, **PRE-EMPTED** seed values, and the join failures.

  The whole comparison's totals follow, with its join failures and member donor mismatches, so a clean field in
  a broken chain never reads as a clean chain. Print the whole comparison with
  `ff9mapkit story-trace <stock runs> --fork <fork runs>` and the same options.
- **Name a chain's members** (`--member FORK=DONOR,...`). A fork run that walks from its own fields into the
  real game writes rows that look exactly like stock's. Without a member set they would match stock as if the
  fork wrote them. The report says so when it sees a fork run do that with no `--member`.
- **A fork whose rows name no donor** (an engine with no ForkDonorPatch row) files its writes under its own id,
  which no field's share holds. The report says so. Map it with `--donor FORK=DONOR`.
- `--donor`, `--script`, `--fork-script`, `--fork-root` and `--lang` work as in `story-trace`, and the run
  digests' notes print under the heading.
- `--trace` and `--fork-trace` take every word after them, so give the field first
  (`fork-report 351 --trace ...`). Both can be repeated.
- These are refused: a trace option without `--trace`, `--trace` with `--explain`, a fork-side option
  (`--member`, `--donor`, `--fork-script`) without `--fork-trace`, and a `--donor` that contradicts a `--member`.
  With `--explain`, `--lang` picks the dialogue's language.

On session 3 of the Dali retrodiction, `fork-report 351` against the round-4-seeded chain names the rung-3
defects with no script reading. The lobby exit's `Bit[2064] := 1` is STOCK ONLY, because the seed stamped it
first (PRE-EMPTED). The seed word `UInt16[296] = 192` is a NEIGHBOUR-BYTE CLOBBER of hub byte 297.
`fork-report 450` against today's unseeded chain says 450 is **no member**, and that every stock write in it,
the ping `Bit[2102] := 1` among them, the fork side made only in the real 450, across member(350)'s seam.

Limits: the trace sees `gEventGlobal` only. ATE seen-state, the party, and the kit's persistent tables / fight
ledger / roll streams are outside it. A key a run never reached is no evidence, and a cut run (no `off`) is
flagged at the top.

## The workflow it fits

In the Workspace, all four steps are on **Fields ▸ Import**; the command-line form is in brackets.

1. **Preview fidelity** (`fork-report <field>`) → pick a field whose verdict is **CLEAN static-roster** for a
   faithful fork (or accept the diorama trade-off for a story-event field).
2. Tick **+ explain NPC logic** and preview again (`fork-report <field> --explain`) → read what the cast actually
   does; if its NPCs need their quest logic, fork **Verbatim** (`--verbatim`), else **Re-authorable** + **Native**
   (`import --native --graft-player-funcs --carry-text`).
3. **Import field** (`ff9mapkit import <field> …`, the recipe it suggests).
4. Add the suggested `[startup]` block (the Editor's *Startup beat* form) so the fork boots in the right beat.

## How it works (read-only)

It adds **no** carry/scanner logic — it reuses `eventscan.scan_objects_verbatim` (the carry `graft_safety`
classification), `eventscan.scan_gateway_entries` (story-gated doors), and the `flags` beat table
(`SCENARIO_MILESTONES` / `nearest_milestone`). ScenarioCounter gates are found by scanning the bytecode for
the comparison pattern `DC 00 7D <const> <cmp-op>` (a *write* uses `2C`/`3F` instead, so writes are excluded).
The Party axis (`scan_party_ops`) and Items axis (`scan_item_ops`) decode their ops straight off the kit's
disassembler — `scan_item_ops` reads `AddItem`/`AddGil`/`Menu(2,id)` and classifies item ids by the engine's
`id % 1000` pool rule (`ff9item.FF9Item_Add_Generic`). The **Party need** (`required`) signal decodes the
literal `B_CONST <CharacterOldIndex> B_PARTYCHK` (`7D <id> 6B`) *only within `0x05` EXPR_STMT ranges* (a bare
`0x6B` elsewhere is an anim-id / jump-table byte, not a party check), mirroring how the `B_PARTYADD` scan is
bounded — grounded on the Ice Cavern's Vivi-gated screens. The **Story writes** axis (`scan_story_writes`) wraps
`eventscan.scan_flags_set` (which decodes GLOB flag writes `05 <glob-var> 7D <i16> <2C|3F> 7F`) and drops
every bit in `flags.non_story_bits()` — the kit's one story-noise mask (`flags.STORY_NOISE_REGION_NAMES`,
chosen by region name) plus the moogle-talk latches (`flags.STORY_SIDE_STATE_REGION_NAMES`). That covers
the stock handshakes (the byte-23 menu guard and boot scratch, and the save-point tent-rest guard), the
Mognet network compiled into every moogle field (the mailbox, the twin switch-64 lock tables long
mislabelled the chest block, the moogle-talk latches and the read-mail payload runs), and the kit's runtime
scratch. It then labels the rest via `flags.bit_region`, leaving the meaningful once-events and worldmap
unlocks. Stock-clear bits (the rest of byte 23, the lock band's margin bits) stay listed, because a write
there is a surprise. So does the kit's outpost word. The mask covers only the **default-band** behavior
Blackboard: a field built with `[behavior] byte_band = "wide"` or any `[siege]` lists its Blackboard resets
as story writes, because the wide band shares the campaign lane and cannot be masked globally. The analysis
(`forkreport.analyze_eb`) is pure over `.eb` bytes and unit-tested offline against a fixture.
