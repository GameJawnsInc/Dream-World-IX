# Fork fidelity — the gap map toward recreating the functioning game from forked fields

> **North star (not a release).** The objective is to keep refining borrowed/forked fields until the kit can
> recreate the *functioning game itself* from them. The measure of progress is **fidelity**: fork a real
> field → does it play identically to the original? This doc is the prioritized gap map — verified
> against real FF9 bytes and the Memoria source; grounded in the current code (citations inline
> in the audit) and the in-repo docs.

## Headline

Fork fidelity is **strong on the "physical" layer and partial-to-absent on the "narrative state" layer.**

- **Physical layer — faithful, in-game proven.** The SCENE dimension (camera math to 0.0005 px, verbatim
  `.bgi` walkmesh frame, native point-sampled per-tile occlusion, MapConfigData lighting) and the static
  mechanics (ladders, jumps, save-point synthesis, encounters, music, after-battle reinit) reproduce the real
  field.
- **Object/NPC carry — ~75% and advancing.** Verbatim `.eb`-entry graft + player-func graft + per-language
  text carry; the **verbatim save-moogle carry is COMPLETE** (P1–P6.1, on master — director graft + the
  spawn-pose fix that resolved both timing bugs). The deferred graft items below are unblocked.
- **Narrative state — the weak axis.** A fork boots with a **zero `gEventGlobal`** and no ScenarioCounter
  unless you add a `[startup]` preset. (Per-door arrival is no longer part of this gap where the import can
  attribute the donor's arrival table — see #9. A field's **entry cutscene** is NOT a separate problem — it
  runs from the field's own `.eb`, so a **verbatim** fork carries it; see #10.)

**Current state: a high-fidelity diorama of a field, not yet a faithful slice of the playthrough** — *via the
declarative carry.* You can fork a story room and walk around it faithfully; the declarative rebuild can't yet
have it *behave* as that story beat.

> **`import --verbatim` changes this for self-contained story fields.** It ships the donor's WHOLE `.eb`
> (entry-0 + every object + every gateway, layout intact) and runs the **real logic** instead of
> re-synthesizing — a faithful *slice*, in-game proven on Dali Inn (the gated door OPENS, the cast gates by
> story beat). It ships the whole `.eb`, so it even subsumes #2b's ref-bearing gated doors (every entry is
> carried) **and now speaks** — it ships the donor's whole `.mes` so its index-txids resolve in the right
> language (in-game proven on Dali Inn: renders + runs the real logic + English dialogue). The only remaining
> item is the cosmetic entrance-fade model-streaming flicker on a debug-menu warp. (`content/verbatim.py` + the
> `[verbatim_eb]` block.) **Each language runs its own donor logic.** The bytecode is not language-identical:
> only 238/818 stock fields match. Window geometry, text pacing and voice ids differ, and field 52's jp `.eb`
> is 12 bytes shorter than us. So import captures every language's `.eb` beside `bin`, and the build composes
> each onto its own layout. A fork imported before this ships the us logic to all seven, and the build warns.
> Byte-level only: the non-English languages have not been playtested yet. **Both field-load levers fire in a verbatim fork** — `[startup]` (boot a beat) and
> `[[on_entry]]` (a gated, once field-load beat) are armed onto the donor's real Main_Init (the shared
> `build._apply_startup` / `_apply_on_entry`), and an `[[on_entry]]` **narration message now SHOWS too**
> (in-game proven on a Dali-Inn verbatim fork): the authored line is appended to the donor `.mes` *above its
> txids* (`build._verbatim_on_entry_messages`, the `--carry-text` trick) so the hook's `WindowSync` resolves
> into it — message + gated state-advance both fire on top of the donor's real logic.
>
> **`import-chain --verbatim` extends this to a CONNECTED SLICE** (a region, not one room). Every member forks
> native + verbatim, and the in-chain `Field()` exits are **retargeted to the chain's own member ids** (the
> `[verbatim_eb] retarget` table, pre-filled from the chain's id assignment) so the doors warp between the
> forks instead of back into the live game; out-of-chain exits stay live seams. Each member ships its donor's
> whole `.mes` at the donor's **own registered textid** (`EVENT_ID_TO_MES` — a valid MesDB key, so the
> FieldScene registers; all 676 forkable fields are covered, so the `1073` fallback never fires; same-zone
> members share a textid and ship identical text → no clobber). `import-chain --verbatim --out C → build-all`
> compiles a drop-in mod whose `.eb`s carry the retargets in their shipped bytes. **In-game proven** (a 4-field
> Dali slice: the doors warp between the forks — ids verified via the debug menu (~) — each screen runs its real logic and
> speaks its real dialogue).

## Play a fork today

In the Workspace's **Fields ▸ Import** tab, pick **Re-authorable** and **Native**, leave **NPCs & props
faithfully** and **Real dialogue, verbatim** ticked, and press **Import field** (CLI:
`import --native --graft-player-funcs --carry-text`); deploy it and warp in via the debug menu (~). **You get:** correct background art with
seam-free per-tile occlusion + correct 3D-model lighting; the byte-exact (multi-floor) walkmesh; the right
camera + control direction; working ladders/jumps; the field's random encounters with the right BGM and a
clean after-battle return; carried NPCs/props that render byte-identically, speak their real per-language
lines, and respond to push/talk. **You don't get:** the field plays in its **scenario-zero state** — every
story-gated NPC/door/event defaults to the not-yet-happened branch (hidden areas may be exposed, story NPCs
absent); you arrive at the donor's **per-door spot** only where the import could attribute its arrival
table (it writes `[[player.arrival]]` rows), and otherwise at the one fixed `[player] spawn` (field 354's
table has an unattributed case, so its import writes no rows); a field-entry **cutscene** is the field's own
`.eb` logic, so a re-synthesized fork drops it (fork **Verbatim** to keep it, or re-author it with
`[[on_entry]]` — a gated, once field-load beat; see #10); exit gateways warp correctly but **don't advance the
ScenarioCounter** unless you add a `[[gateway]]` `set_scenario`/`set_flags`.

Note: on the command line the extra carry is **opt-in** (the three flags above). A plain `import` already
carries the field's objects so they render (verbatim `[[object]]` entries; any that call a donor player
function come over init-only), but without the flags their push/talk interactions, their real text and the
save point stay behind: `--graft-player-funcs` adds the interactions, `--carry-text` the dialogue,
`--save-moogle` the save point. For the most faithful single field pick **Verbatim** on the Import tab (CLI
`import --verbatim`); for a connected region, open **More ways to import ▸ Browse FF9 regions…** with
**Verbatim** ticked (CLI `import-chain --verbatim`) (each member runs its real logic + speaks, doors wired to
siblings — the scenario-zero caveats above are then governed by each donor's real story gating, presettable
per-member with `[startup]`).

## Solved (faithful today)

- **SCENE** — camera math (decompose/synthesize, `k=14/15`, exact scale-1 canvas map, yaw, character-offset
  measured 0); walkmesh frame (`vert+orgPos+floor.org`, verbatim `.bgi`, 7-floor seam reconcile); native
  seam-free per-tile occlusion (`--native`, no `.bgx`) + MapConfigData lighting (native, `--editable` AND a
  plain BG-borrow `import`: the donor MCF lights + shadows every carried object; a reshaped editable walkmesh
  re-keys its per-floor lights, a borrow keys exactly on the donor's own `.bgi`).
- **WALKMESH IDS (guarded)** — donor code keys on walkmesh triangle ids / floor indices as LITERALS
  (`B_BGIID`/`B_BGIFLOOR` compares + switches, `EnablePathTriangle`/`EnablePath` immediates — 210 of 818 stock
  scripts — plus the engine's own C# hotfix tris that fire on forks), so a fork that REBUILDS the donor mesh
  (`[walkmesh] obj`) can silently re-point them; the fork walkmesh-literal lint (`build._lint_fork_walkmesh_ids`,
  at build / `walkmesh verify` / `lint`) warns and never rewrites donor bytes. Fix: keep the donor mesh
  (`[walkmesh] bgi = "walkmesh.bgi"`), or reshape without adding, deleting or reordering faces (the editable OBJ
  round trip preserves every id).
- **WALKMESH ATTRIBUTES (carried)** — each triangle's attribute byte: the alternate footstep (0x1000, on 325 of the
  674 stock walkmeshes) and the door strips closed to the player (0x8000, 139 walkmeshes; 0x4000 for NPCs only
  inside 0xD001). A
  `[walkmesh] obj` rebuild used to stamp 0x0001 on every triangle; the build now carries each triangle's byte from
  the donor `walkmesh.bgi` -- by its `o floor_<N>` floor (stock is 98.6% per-floor uniform), the same face, or
  position (`build._carry_tri_attributes`; 674/674 stock fields exact unedited, renumbered, nudged or with the floor
  names stripped, a floor moved or deleted: 0 wrong -- `studies/walkmesh-attrs/`). The import writes the donor
  Zidane's footstep pair as `[player] footstep` / `footstep_alt`, so the carried floor is audible. Not carried: a
  donor's walkmesh ANIMATION (2 stock fields, 404 and 2930), whose frame triangles load active after a rebuild,
  and the per-triangle slope normals.
- **MECHANICS** — navigable ladders (single/multi-rung/bent-vine) + jumps (Ice-Cavern arcs), verbatim;
  save-point synthesis (`Menu(4,0)`, save→reload into a custom field works); spawn-off-trigger guard.
- **BATTLE** — random-encounter scene/frequency/pattern carry + field BGM (entry + after-battle resume) +
  tag-10 Main_Reinit after-battle fix.
- **OBJECTS** — verbatim `.eb`-entry graft, STARTSEQ-helper closure, player-function graft, op78 expr-uid
  remap, multi-`DefinePlayerCharacter` normalization.
- **TEXT** — verbatim per-language `.mes` carry for grafted NPC tag-3 dialogue + text player funcs, remapped
  to a clean TXID band; byte-identical when not carried.
- **FLAGS** — read / name / create / recreate `gEventGlobal` + `flags-diff` + `save-edit`; reserved-band lint.

## Prioritized worklist (biggest leverage first)

A **graft-code** tag = a fix would edit `content/object.py` / `content/player.py` / `eventscan.py` /
`content/savepoint.py` / the `extract.py` graft code. The save-moogle carry **LANDED**,
so the graft-tagged items (#9, #11, #12) are workable too (no longer deferred). Orthogonal items remain the lowest-risk picks.

| # | Gap | Sev | Diff | Graft code | Status |
|---|-----|-----|------|:---:|-----------|
| 1 | ~~**Story-flag / scenario presets** — a fork boots at scenario-zero~~ | **blocker** | medium | no | **LANDED** — the `[startup]` block (boot in the right beat). |
| 2 | ~~Story-branch **doors** collapsed (`if(flag){Field(A)}else{Field(B)}`)~~ | major | medium | no | **LANDED + IN-GAME PROVEN** — self-contained gated doors carried verbatim; the others become one `[[gateway]]` with `later` (see below). |
| 3 | ~~Scenario-counter doesn't advance on exit → chaining forks never progresses the story~~ | major | medium | no | **LANDED** — `[[gateway]]` `set_scenario` / `set_flags` on walk-out. |
| 4 | ~~**BG-borrow black-screens area<10** (Alexandria area1, Cargo Ship area0)~~ | **blocker** | easy | no | **LANDED** — `import` auto-routes area<10 to `--native` (in-game proven). |
| 5 | ~~Talkable-stub / dangling-player-tag **softlock / wrong-text on a plain (no-flag) import**~~ | major | medium | no | **LANDED** — build-blocking dangling-tag error + un-carried-text lint warn. |
| 6 | ~~Battle-scene BGM lost on a fork (the `(fldMapNo, scene)` song lookup misses a custom id)~~ | major | medium | no | **CLOSED + IN-GAME PROVEN** — random-encounter prefill + scripted-battle `[[battle_bgm]]` carry, both via scene-keyed BattlePatch `Music:` lines (see "Battle BGM (#6)" below). |
| 7 | ~~Large scrolling field unverified in real gameplay (math implemented + unit-tested only)~~ | minor | easy | no | **VERIFIED IN-GAME** — wide Alexandria Main St (3000) scrolls 1:1. |
| 8 | BG-borrow `.bgx` tile seams (bilinear path; edge-bleed exists only on the editable path) | major | medium | no | OPEN (mitigated) — steer faithful forks to `--native` (seam-free); optionally port edge-bleed into the `.bgx` writer. |
| 9 | ~~Per-door spawn arrival — one spawn regardless of entrance~~ | major | hard | was yes | **LANDED + IN-GAME PROVEN** — Arrival diagnostic + real-arrival default spawn (see below). |
| 10 | Field-entry cutscene on a fork | major | **mostly SOLVED** | no | **Premise corrected, covered both ways** — `--verbatim` carries the real cutscene; `[[on_entry]]` re-authors one (see below). |
| 11 | Non-tag-3 / choice/menu window carry — carried NPCs' choice prompts + event windows still point at donor TXIDs | major | medium | partly | OPEN (mostly covered + lint-warned) — residual = 2 niche fields' `[[gateway_carry]]` windows (352, 552); use `--verbatim`. |
| 12 | Non-Zidane player donors (~8%, Garnet/Steiner rig clip-id mismatch) | major | hard | **yes** | OPEN — clip-id remap table per donor rig, or carry the donor party-member as the fork player. **Defer** (player.py). |
| 13 | Per-fork battle-background override (scene_id maps to BBG globally) | major | hard | no | OPEN (low priority) — only when minting a scene that reuses vanilla gameplay but a custom BBG; battle-pillar enhancement. (Not to be confused with **#13b**, the story-event director/roster tail, which LANDED — see "The next step".) |
| 14 | ~~Make a forked field's render-only NPCs interactive (talk-handler graft closure)~~ | major | — | **was yes** | **CLOSED — PROVEN INFEASIBLE** — `--verbatim` is the answer; `fork-report --explain` reads the quest (see below). |
| 15 | BG-borrow / `--editable` / non-verbatim `--native` imports lose the donor's **ambient sound** (F-IMPORT) — the synthesized `Main_Init` takes `Int16[9]`/`Int16[11]` from the blank (65535, none), so the room is silent where stock plays its ambient | minor | medium | no | OPEN — carry the donor's ambient ids and its start into the synthesized `Main_Init`; `--verbatim` keeps it today. The report/clear tail itself is restored in every synthesized build (`content/ambient.py`). |

**#2 — gated story-branch doors (LANDED + in-game proven).**

*What the import writes.* A doorway with several exits that is not carried whole (83 in the real fields) becomes ONE
`[[gateway]]`, with a note, the other exits as a commented `later` row each, and a count/warning. It leads where the
real door does before anything has happened: `eventscan.exits_at_start` runs the script's conditions on an empty save,
which settles 36 of the 83. The rest also ask where the player stands or what a room variable holds; they get the last
exit in the script. `later` turns the door to another exit once a story flag is set
([FORMAT](FORMAT.md#a-door-that-leads-elsewhere-later-later)).

*Never two gateways on one spot*, gated or not. The engine asks only the first armed region that holds the player
(`EventEngine.TreadQuad` breaks out of its loop there), and a flag gate sits inside the region's own function, so a shut
door still answers and the one under it is dead. Stock agrees: where two of its regions share a zone (23 places),
`Main_Init` arms one of them by the story, and in the one field that arms both (1362) one of the two never fires.
`lint_logic` and `lint_campaign` warn about rows that share a spot.

*What is carried verbatim (#2b).* A real `if(flag)` door is a complex multi-flag state machine, not a
simple gate, so it is carried **VERBATIM** — `scan_gateway_entries` classifies it, the import emits a
`[[gateway_carry]]` block + `.gatewayN.bin` sidecar, and `graft_gateway_entry` grafts the whole entry +
retargets its `Field()` ids (its GLOB conditions then read the `[startup]` story state). A forked Dali Inn
gated door stays **closed at scenario-zero** (reads GLOB flags 2064/2073/2078). 40 fields have them;
**35/~50 gated entries are self-contained (carried)**.

*Player-call doors.* The 17 ref-bearing entries (15 fields) were census-classified by ref TARGET (closing
worklist #3): **player-call doors** — the door `RunScript`s the PLAYER (walk-through choreography; a call
by PC entry index aliases to uid 250 on multi-PC fields) — are **CARRIED with `--graft-player-funcs`**:
the called funcs join the player-func graft plan (a new `"walk"` safety tier admits gesture+scripted-walk
bodies in the door lane only; the NPC lane is unchanged), and the door's calls are remapped at build via
the object-carry ref machinery (`[[gateway_carry]]` `player_calls` + `donor_entry` + `donor_player_entry`).
The census-vetted carries — all 3 in-game proven:

- **254** (Evil Forest) — the first-crossing one-shot sequence walks the player through; the repeat
  crossing takes the plain warp.
- **553** (Lindblum Inn) — the sprint-entry slow walk-out is faithful; needed the ARMING-ORDER fix: the
  carried door's `InitRegion` must come AFTER the player's `InitObject` in Main_Init, since creation order
  is engine tick order and a door armed first lets the controller re-stamp run speed over the script's
  `SetWalkSpeed(30)` mid-handshake — `edit.activate(after_player=True)`.
- **1904** (Treno) — the FULL door-open choreography: the turn+reach gesture, the door art swinging open
  via BG tile animation riding the native fork's verbatim scene data, and the slow push-through walk.

*What stays verbatim-only, and why.* The rest stay ungated seams **by proof, not by gap** — their refs ARE
the field's own cutscene logic (sibling funcs hold the real `Field()` warps + Main_Init calls — 2504's
warp-sequence even hides behind a leading `WindowSync` as safety `"text"`, which is exactly why the door
lane accepts only `"clean"`/`"walk"`); shared-script (350), party-band (2222), and mixed/sibling refs
(403, 507, 556, 1423, 1451 non-Zidane, 1602, 1606, 2173, 2221, 2504) are `--verbatim`-only — the same
closure class as #14.

**#9 — per-door arrival (LANDED + in-game proven; the synth-side table CLOSED by the field-entry arc).**
`eventscan.scan_player_arrivals` decodes the real per-entrance arrival table; `fork-report` gains an **Arrival** line
flagging fields with >1 spawn point, and `extract_field` defaults the synth `[player] spawn` to the donor's REAL main
arrival (Dali fork moved `(83,209)`→ real entrance `(439,-122)`). The old caveat — "a synth fork can't reconstruct the
per-DOOR table" — no longer holds: `eventscan.scan_arrival_table` now ATTRIBUTES each placement to its entrance (the
switch case values / if-chain conds), every non-verbatim import emits the donor's table as **`[[player.arrival]]`**
rows (one per entrance it can attribute; where none attribute — field 354's case has no parseable run — it writes
no rows and the fork lands every door on the single `[player] spawn`), and the build compiles them back into a real `D8:2` dispatch (in-game proven on the ARRTEST self-loop; the donor's
exits carry their `D8:2` writes through the retarget, so the numbers stay in sync). `--verbatim` remains the byte-true
form; the known residual is `y` (a donor block that also sets `D9(2)` re-emits x/z-only — `studies/field-entry`).

**#10 — field-entry cutscene (premise corrected).** The old "entry cutscenes fire from a C# `NarrowMapList` table" framing was
**wrong** (`NarrowMapList` is the camera-WIDTH / widescreen table, zero cutscene logic); a field's entry cutscene runs from its
own `.eb`. So `--verbatim` carries the real cutscene (proven — Vivi/field 100's opening), and `[[on_entry]]`
(`content/onentry.py`) re-authors a gated, once entry beat for a synth fork. The only residual is cosmetic + keyed on the
donor's real id (a few per-camera `RestrictedCams` widths; ~10 raw per-actor tweaks; field-70 FMV. The map width itself
follows the donor on the fork-gate engine, `s23`).

**#14 — render-only NPC talk-handler graft (closed, proven infeasible).** A census of all 675 fields under maximal
grafting found **55 NPCs / 36 fields lose their tag-3 talk handler, and 0 are blocked only by a graftable gesture** — a dropped
tag-3 is the field's quest logic, inseparable from its text/economy/geometry. `--verbatim` already carries it byte-for-byte
(the standing answer); shipped instead: `fork-report --explain` decodes any field's NPC routines to readable English.

## The next step

**Landed:** #1 (`[startup]` presets), #2 (gated story-branch doors), #3 (`[[gateway]]` on-exit advance —
`set_scenario`/`set_flags`), #4 (auto-`--native` for area<10 — a plain `import` of an early-game field
now works, in-game proven), #5 (softlock + un-carried-text lint), #9 (per-door arrival: the Arrival diagnostic +
a real-arrival default spawn, in-game proven), **#10** (premise corrected — entry cutscenes are `.eb`-borne,
carried by a verbatim fork; `[[on_entry]]` re-authors a gated entry beat for a synthesize fork), **#13b** (the
story-event director/roster tail — roster-by-beat analyzer, synth director-skip, stacked-pair dedup, walkable
spawn; the director note in `fork-report` still says "gap #13"; table row #13 is the separate battle-background
item), #6 (battle BGM, closed + in-game proven — see below), and #14 closed as proven-infeasible (`--verbatim` is the answer; `fork-report --explain` reads the quest).
Plus the verbatim save-moogle carry (P1–P6.1) and the verbatim `.eb`+`.mes` fork (`import --verbatim`).

**The small/orthogonal narrative-state backlog is now CLEAR.** What remains is bigger or belongs to another pillar:
- **#13 (battle-bg)** — a battle-pillar item (per-fork BBG on a reused vanilla scene; minting a fresh scene
  already sidesteps it). #6 (battle BGM) is closed.
- **#8** — BG-borrow `.bgx` tile seams: already mitigated (faithful forks use `--native`, seam-free); porting
  edge-bleed into the `.bgx` writer is a low-priority cosmetic.
- **#11** — gateway-entry window carry+remap: only 2 niche fields; now lint-warned (use `--verbatim`).
- **#12** — non-Zidane SYNTH donors (rig clip-id mismatch): `--verbatim` already plays them identically + the
  controlled PC is computed; `fork-report` warns on a `--swap-player` gesture glitch. Synth is lossy by design.

Extraction of *which* flags a real prior field sets is now **surfaced** by `fork-report`'s **Story writes** axis
(`scan_story_writes`): run it on a *predecessor* field to read the meaningful `gEventGlobal` writes (once-events /
worldmap unlocks, noise-filtered + region-labeled) a downstream fork should seed via `[startup]`. The author still
*asserts* the beat — their game knowledge outranks the raw list — but the candidates are now discoverable offline.
With a recorded walk, `fork-report <field> --trace` (story-trace rung 4, [FORK_REPORT](FORK_REPORT.md)) replaces
the candidate list with what the field's scripts actually wrote, and with `--fork-trace` it names each write a
fork misses, adds, pre-empts or clobbers in that field.

## The carry decision — bring-in vs drop vs impossible (fork-mode taxonomy)

> A cross-dimension consolidation, verified against real FF9 bytes and the Memoria source; every
> "impossible/should-not" call was adversarially challenged, and the corrections are folded in —
> refuted claims are NOT carried forward; two were re-verified against live code before landing here.
> It reframes the "Solved vs worklist" split above into the question an author actually faces per content type:
> **should a fork carry this, drop it, or accept it as lost?** The entry-camera `entry_settle` dig is what surfaced the
> need — it isn't a fidelity *bug*, it's the band-aid for one genuinely-impossible item, and telling that apart
> from donor identity a fork should drop is the whole point.
>
> **Now machine-queryable per field** (kit 0.9.98, +v2 0.10.0): `ff9mapkit fork-report <id>` operationalizes the
> taxonomy so you don't consult the table by hand — an **Area title** line (the donor-identity card you DROP on a
> reuse / keep on `--verbatim`) and a **Lost on mint** section (the engine behaviors keyed on the real `fldMapNo`
> a fork could lose: walkmesh hotfix, narrow-map and narrow-camera letterbox, Chocobo dig HUD, intro FMV, **ATE
> achievement**, per-actor tweaks — each noted reproduced (by the fork-gate engine for a fork that records its donor,
> or by the kit) vs fork-in-place; only the unreproduced ones reach the verdict). Backed by `idgated.py` (+ the baked
> `_narrowmap_data.py` widths) and `walkmesh_hotfixes.py`. **v2 (kit 0.10.0):** the **ATE achievement** is per-field —
> the *ATE80* trophy is keyed on `fldLocNo`, and `fldLocNo == eventIDToMESID[fldMapNo]` (`HonoluluFieldMain.cs`),
> i.e. the field's registered MES id, which a fork inherits with its donor's text block; `idgated` resolves it from
> the baked `EVENT_ID_TO_MES` and flags the one raw inner compare (field 956). And the
> **Verdict** line now SYNTHESIZES across every axis: the recommended fork MODE (`--verbatim` when the field has
> story-gated cast/logic / a non-Zidane player / party or item grants / per-door arrival — plus a `[startup]`
> beat; else `--native`) and a lost-on-mint fork-in-place steer. Plus an **Entry settle** line (coarse flag): a
> SCROLLING field's smooth-cam eases onto the spawn on warp-in, and a SYNTH fork reveals immediately so the ease
> is VISIBLE (worst on a debug-menu/hard warp) — so it flags "scrolling → a `--native`/BG-borrow fork may drift; add
> `[camera] entry_settle`; `--verbatim` masks it." (A fixed-camera field shows no line.) The exact frame count is
> still a playtest tune; the flag answers *whether* you need it.

### The governing principle

**The taxonomy is fork-MODE-relative, and one engine fact decides almost every call: is the behavior owned by the
field's `.eb`/`.mes` bytes, or by an engine table keyed on the donor's real `fldMapNo`/FBG-name?**

- **Donor-IDENTITY content** (area-title card, scenario cutscene roster, the donor's lines, its doors, its player
  rig, its encounter table/BGM) is **`.eb`/`.mes`-owned** → **BROUGHT-IN under `--verbatim`** ("BE this field" — you
  ship the whole `.eb`+`.mes` and want exactly this) and **DROP under BG-borrow / repurpose** ("reuse the room" — the
  hub borrows Mognet's room but is NOT Mognet). NATIVE-SYNTH sits between: faithful *physical* layer + carried
  objects/text where graftable, but **re-synthesized logic that boots at scenario-zero** — it keeps the diorama and
  drops the narrative *machinery* (warp-directors, rotating roster).
- **IMPOSSIBLE is the residual no mode can reconstruct on stock Memoria**, and it is *narrow*: almost entirely
  **engine tables keyed on the real `fldMapNo`/FBG-name** that a minted id (≥4000) is simply absent from, with **no
  `.eb` opcode reach**. For each, a DLL patch *would* solve it (the `s23` narrow-map
  patch is the template) — and the shipped **`s23`–`s33` patch suite** (see below) now does exactly that for most of them.
- **Perspective movement arcs are NOT a genuine residual** (corrected — an earlier draft called ladder
  climb-arcs / jump parabolas / the save-Moogle pop-out "copy-only, never generated from scratch"; that was wrong).
  These arcs are authored in **world coordinates**, and the engine projects world→screen through the fixed camera
  automatically (the solved scale-1 camera math) — so the "perspective" is **free**, there is nothing to hand-tune in
  screen space (`climb_arc_body`: *"the engine projects every world rung through the camera, so the climb traces the
  painted ledge for free"*). The real state per mechanic:
    - **Ladders — generated from scratch TODAY.** `navigable_climb_body` / `inject_navigable_ladder`
      (`content/ladder.py`) derive FF9's real navigable climb (line equation + height band + held-d-pad loop +
      mount/dismount) from just the **two world endpoints** — *"any new painted vine just supplies its own two
      points (read off the paint guide, same as walkmesh placement)."* Decoded byte-for-byte from field 706
      (Gizamaluke vine) and reproduces 706's loop verbatim for 706's endpoints. NOT copy-only.
    - **Jumps — generated from scratch TODAY (IN-GAME PROVEN).** `jump_arc_body(to, via=, steps=)`
      (`content/jump.py`) generates the census-modal Ice Cavern hop template from just the landing
      point(s) — grounded byte-for-byte (all 6 of field 301's real arcs regenerate identically from
      their coords; a 15-field/51-hop full-game census pinned the template + the leap/land sfx pair +
      the modal 11-frame duration). `[[jump]] to = [x, z, y]` is the authoring surface; `jump = "file"`
      stays the faithful verbatim lane. NOT copy-only anymore. In-game proven (slot-4003
      demo: single-hop both directions at 16/6 frames + a two-hop `via=` crossing — "good").
    - **Save-Moogle pop-out — ALSO generated from scratch** (`reveal_style = "barrel_pop"`:
      the pop is a VERTICAL hop derived from the container's own spot + `reveal_height`, nothing
      hand-copied; the census-invariant airborne spine from the 4 canonical donors). The
      full-protocol decode closed its last live bug, in-game proven (the perch-side walkmesh snap —
      pathing now per-spot: floor attaches, off-floor detaches; the user identified the same snap as a
      LATENT STOCK-GAME bug — the real 407 moogle can get stuck in its barrel, saved in situ only by
      its off-mesh cask corner). Nothing in this arc-generator class is copy-only anymore.
    - **The single genuine-eyeball residual: the off-floor height** (a jump's apex, a ladder's top, the moogle's
      pop height). The floor walkmesh pins depth *at floor level*, but these mechanics leave the floor plane, so
      that one number is read off the painting + confirmed manually in the in-game playtest loop. An **authoring
      task** like placing the walkmesh or painting the BG — NOT an engine wall and NOT an asset-absence impossibility
      (contrast cross-rig gesture remap below, where the clips literally do not exist).

**Decision shortcut:** `.eb`/`.mes`-owned → flips by mode (verbatim keeps, repurpose drops). Keyed on a real
`fldMapNo`/FBG-name engine table → mode-independent and IMPOSSIBLE on a mint.

### The author's decision rule

Pick the fork's PURPOSE first; the mode and the carry/drop list follow.

1. **Faithful replica ("be this field") → `--verbatim`.** Carry everything (`.eb`+`.mes` whole, only `Field()`
   retargeted). Then: **assert the beat** with `[startup] scenario=N` (a verbatim fork still boots scenario-zero —
   `gEventGlobal` is the save blob, not in the `.eb`; this is what makes the carried directors/roster/gated-doors/
   area-title behave). **Keep the donor id IN-PLACE** iff you need a real-`fldMapNo`-gated engine behavior
   (narrow-map masking, Chocobo live-HUD, ATE trophy) — otherwise accept those as lost on the mint.
2. **Reuse-the-room ("new purpose") → plain `import` (BG-borrow) or the hub generator.** Carry no donor-identity by
   default: **suppress** the area-title (`hide_area_title`), author your own `[[npc]]`/`[[choice]]` dialogue and
   `[player] model=`, emit no donor `[encounter]`/`[music]`, let the synth director-skip drop warp-directors (a plain
   import still writes the donor's `[[object]]` blocks — delete the ones the new room shouldn't have). Author
   the new graph (your `[[gateway]]`, retargeted exits, a synth `Menu(4,0)` save point). **Keep the
   `[camera] entry_settle = "auto"` line the import already wrote** (every non-verbatim import writes it: a thin
   synthesized Main_Init reveals immediately, and the black-hold is the *faithful* answer, the same
   convergence-behind-black the real game uses; `"auto"` computes the frames from the spawn's warp-in delta).
   Replace it with a frame count to tune the hold, or delete the line to drop it. Single-owner discipline: the HUB owns field-70; per-journey items via scripted
   `give_item`, not the global CSVs; accept `Leveling.csv` as a global default.
3. **Faithful diorama, re-synthesized logic → `import --native --graft-player-funcs --carry-text`.** Room contents
   without its story machine. **Fall back to `--verbatim`** when the field has a moving platform/lift (no synth
   tile-motion injector), a non-Zidane player (synth refuses the anim-bearing rig), or per-door arrival that matters
   and the import wrote no `[[player.arrival]]` rows for it.

### IMPOSSIBLE on stock Memoria — the genuine engine residuals

All keyed on the real `fldMapNo`/FBG-name or a fixed compile-time structure with no `.eb` reach — so they are
impossible on a *stock* engine. The shipped **`s23`–`s33` fork-donor remap patch suite** (a custom Memoria build,
bundled in the public engine zip) now restores most of them by wrapping the hardcoded `fldMapNo == N` gates with an
effective-field-id; the `s22` debug menu (~) ships in the same bundle as a user-facing tool. (This table predates
the patch-suite shipping decision — the current public summary of what's stock vs. patch-restored vs. genuinely
blocked is in [`ENGINE.md`](ENGINE.md). The rows below mark what stays genuinely engine-blocked even with the patch set.)

| # | Residual | Why engine-blocked | Stock band-aid |
|---|----------|--------------------|----------------|
| 1 | **Entry-camera ease elimination** | `SmoothCamDelay`/`SmoothCamActive` engine internals; player binds AFTER the snap window; no `.eb` op re-arms it. (`SmoothCamExcludeMaps`, the hardcoded real-id set in `FieldMap.cs`, is NOT the residual: `s33` looks it up through `EffectiveFieldId`, so a fork that records its donor inherits the donor's exclusion. Only the ease itself remains.) **Universal across all synth modes** — verbatim only *hides* it behind a long real entry sequence. | `entry_settle` black-hold (faithful, not a kludge) + source-side `WARP_FADE`. Runtime `CameraStabilizer` is per-user (`Memoria.ini`) → a baked `Wait` can't adapt; offline default-stabilizer estimator is UNBUILT-not-impossible. |
| 2 | **ATE seen-state + ATE80 trophy** on a custom id | `EMinigame.MappingATEID` keys on `fldLocNo` (= the registered mes id), and every kit import keeps the donor's text block, so the location key carries. Its inner `fldMapNo` compares are wrapped by `s65` except field 956's. Left: Gargant-956's compulsory ATE, and a NOVEL field (own text block, no row). Source-derived; not yet observed in-game. `AteCheck` lives on `AchievementState`, not `gEventGlobal`. | Fork 956 in-place on the real id. |
| 3 | **Narrow-camera letterbox** (`NarrowMapList.RestrictedCams`) on a mint | The map width itself is restored (`s23` looks `MapWidth`/`ConditionalForceNarrow` up by the donor id, `s65` wraps FieldMap's widescreen setup). But `RestrictedCams` holds one camera of 24 fields narrower than the field, and `PSXCameraAspect.LateUpdate` reads it on the raw `fldMapNo`; no patch touches that file. | Fork in-place. |
| 4 | ~~Chocobo live dig-HUD~~ **restored by `s24`** | `EventHUD.CheckUIMiniGameForMobile` reads a `fldMapNo` alias `s24` routes through `EffectiveFieldId`, so a donor-recorded fork of 2950–2952 gets it. The instruction popup keys on text zone 945, which a fork keeps. (On PC the MinigameHUD prefab is mobile-only; the state still keeps player control on during the dig.) | — |
| 5 | **Field-70 FMV + ~10 per-actor tweaks** on a mint | Field-70's gates (`LoadFieldMap`, `BG_init`, `BGI_DEF`, the actor updates) stay on the raw id. `FieldMapActor.cs` has `fldMapNo`-keyed per-actor tweaks; `s65` wraps 661/2102/2107/3002, the other 10 stay raw. *Generalizes:* any raw-`fldMapNo`-gated engine behavior is lost on a mint. The census is baked (`fieldmapactor_tweaks.py`) and surfaced by `fork-report`'s "Lost on mint" (NOT reproducible by the kit -- reporting only). | Retarget the stock field-70 override rather than mint FMV behavior. |
| 6 | **A brand-NEW FMV slot** (beyond FMV000–060) + paired audio | `MBG.MBGDiscTable` is a fixed `static readonly` jagged array `MBG.Seek` indexes directly — no `.eb` reach; `.akb` audio is name-keyed (doubly blocked). | Reuse/repoint an existing slot (proven by hand on FMV000; not yet a kit command); the `.bytes` layer is open. |
| 7 | **Per-fork BBG/tuning on a REUSED vanilla scene** | scene→BBG resolves `Info.BattleBackground ?? MapModel[...]`; `BattleBackground` is the `[PatchableField]` override point but still **per-scene-id global**, no per-field dimension; `raw16`/`raw17` are per-scene-id whole-file. | **Unnecessary**: MINT a fresh scene (`battle-import --fork-scene`) → its own BBG + tuning on stock. |
| 8 | ~~A brand-NEW custom playable member~~ **solved DLL-free by `[[playable]]`** ([tutorial 15](tutorials/15-playable-character.md)) (13th+ in menu/battle/save) | `CharacterId` is a fixed 0–11 compile-time enum; fixed-layout save (`PLAYER[9]`); `SetupPartyUID` can't bind a no-event-id member. What the kit does instead: `[[playable]]` allocates the character through the CSVs, with zero engine changes. | See [FORMAT.md `[[playable]]`](FORMAT.md#playable--a-brand-new-custom-playable-character) for its known limits. |

`tests/test_idgated.py` and `tests/test_fieldmapactor_tweaks.py` read `memoria-patches/` and fail when a patch wraps or
unwraps a gate these rows (and `idgated.py`) rely on.

**One** residual is **not engine-fixable at all** (no DLL helps): **cross-rig gesture remap** — 0/15 of a Vivi
cutscene's clips have a Steiner equivalent in the global `AnimationDB`, and a DLL can't invent artist-authored
clips. The faithful answer is `--verbatim` with the original rig. *(An earlier draft also listed "from-scratch
perspective arcs/pop-out" here — that was WRONG and is corrected in "The governing principle" above: those arcs are
world-space + engine-projected, and ladders, jumps and the save-Moogle pop-out all generate from scratch today.)*

### SHOULD-NOT — donor identity to DROP on a reuse (flips to BROUGHT-IN under verbatim)

The genuinely-new category. Each is correct-and-wanted under `--verbatim` (the fork BE-comes the field) and wrong
under BG-borrow/repurpose. Most are already handled; the gaps are flagged.

- **Area-title card** ("Mognet Central"/"Ice Cavern") — donor-identity name overlays. HANDLED: `[field]
  hide_area_title=true` → `content/areatitle.hide` prepends `ShowTile(i,0)`; hub auto-emits. In-game proven (hub 4600).
  **Now also auto-suppressed on a `--native`/`--editable` synth fork** (kit 0.9.97): the leak isn't BG-borrow-only
  — the title is keyed on the scene `mapName` (`FieldMapLocalizeAreaTitle.GetInfo`) and active-by-default, so a synth
  fork ships the donor scene's overlays with no donor `.eb` to fade them (static card). `import --native`/`--editable`
  of an area-title field auto-emits `hide_area_title` + `area_title_overlays` (via `areatitle.title_range`);
  **`--verbatim` is left untouched** (it carries the donor `.eb`'s real scenario-gated show+fade — title wanted there).
  **IN-GAME PROVEN by A/B:** two native Mognet Central (3100) forks — id 30006 *without* the hide shows
  the static "Mognet Central" card (the leak is real for native forks), id 30005 *with* the auto-emitted hide shows
  no card (the suppression works).
  **Engine name-keyed gates — investigated + closed (no fix needed for English).** The s32 census
  flagged two name-keyed engine gates for the area title; a follow-up engine read RESOLVED them as a non-issue:
  `FieldMap.SetFieldMapAtlasName` (the `atlas_<lang>` rename) has **zero runtime callers** (dead code — the runtime
  atlas load is a flat `"atlas"` load in `BGSCENE_DEF.LoadAtlasAndEBG`), so the feared "fork loads a localized atlas it doesn't
  ship" path does not exist; the title lettering is in the base `atlas.png` (exactly why the 30006 A/B above renders
  it). `FieldMapLocalizeAreaTitle.GetInfo` runtime use is only `BGSCENE_DEF.LoadLocalizationInfo`, which
  **returns early for US/English** and otherwise loads a `_<lang>.bgs` title-*geometry* sidecar from the field's own
  folder. So the ONLY residual gap is **non-English localized title geometry on a native/editable fork** (it shows the
  English title to JP/FR/… players); closing it needs the kit to ship the donor's 7 `_<lang>.bgs` sidecars per fork +
  a `GetInfo` `EffectiveFieldName` wrap — cosmetic, non-English-only, **intentionally not done**. BG-borrow and
  same-name (donor-named) forks already get localized titles (their `path`/name resolve to the donor bundle).
- **Scenario cutscene roster / warp-directors carried as standing NPCs** — HANDLED on synth (`_loop_warps` drops any
  LOOP firing `Field()`; 2-shopkeeper→1 proven) and BG-borrow (carries no `.eb`). The destructive synth-drop keys
  on `Field()` (0x2B) ONLY — **deliberately narrow** (spares animated props + the save-Moogle puppet, per worklist
  #13b). **CENSUS-SETTLED: the "pure phase-switch rotation director" is a PHANTOM — do not widen the
  drop to 0x06.** Sweeping all 818 fields for a pure phase-switch LOOP (op 0x06, no 0x2B): **527** exist, but the
  ONLY roster-ish op any of them contains is `CreateObject` (41 LOOPs) — and `CreateObject` is a SELF op (engine
  0x1D = *"place/replace the 3D model on the field"* for the object itself; `build_npc_init` uses it as
  `CreateObject(D9(0),D9(4))`). **ZERO** contain `InitObject` (0x09, the only "init ANOTHER object's roster" op),
  `SetModel`, `Show/HideObject`, or `SetObjectIndex`. So a phase-switch LOOP never rotates OTHER cast — cast
  rotation is a **Main_Init `InitObject`-gating** phenomenon (decoded by the roster analyzer, authorable via
  `[[npc]] scenario_min/scenario_max`). The 41 are **self-morphers** (an object re-placing its own model by phase —
  e.g. field 115's Mognet moogle), which MUST be spared; widening the drop to 0x06 would be **41 false positives, 0
  real directors**. The only residual is the universal synth property — a self-morpher shows its scenario-zero
  appearance on a synth fork — covered by `--verbatim` (faithful) or authoring the beat window declaratively. The
  advisory `forkreport._is_director` stays wider (0x2B OR 0x06) for the REPORT (harmless over-flag); the destructive
  drop stays 0x2B-only. Asymmetry by design, and now proven not to leave a real gap.
- **Donor talk dialogue / choice prompts** as the room's words — opt-in + import-only, so a plain import ships none.
- **Donor player identity** (you-become-Vivi) in a hub — plain import carries no player `.eb`; the hub declares its
  own `[player] model=` Moogle. (And `--swap-player --neutralize-gestures` trades a cutscene rig's emoting for
  not-glitching when reusing a cutscene field for free-roam.)
- **Donor exit destinations pointing back into the live game** — `verbatim.remap_fields` retargets in-chain `Field()`
  (0x2B), leaves out-of-chain as commented live seams. ⚠ A WorldMap (0xB6) lift/gateway exit needs the SEPARATE
  `worldmap_inject` path — any "retarget the exits in a chain" guidance must name BOTH link modes.
- **Donor party-reset on entry** (`SetPartyReserve` 0xB4) overwriting an authored `[party]` — surfaced (advisory
  `party.field_resets_party`, verbatim path), not stripped.
- **Per-fork single-owner globals** — field-70 New-Game ownership (a non-hub slice must not hijack it; `deploy_journey`
  refuses New Game unless `--wire-newgame`), per-journey items baked into global `InitialItems`/`DefaultEquipment` CSVs
  (`lint_manifest` warns → scripted `give_item`), per-fork character GROWTH (`Leveling.csv` is whole-file
  highest-wins, single-owner — the *curve* is authorable on stock; making it differ *per-fork* is the same
  single-owner-global limit as items, so accept the global default).
- **Per-door D8:2 arrival table** — NOTE: this is a **fidelity item, not donor-identity-to-drop**, and it is now
  BUILT (#9): a non-verbatim import writes the donor's attributed table as `[[player.arrival]]` rows and the build
  compiles them back into a `D8:2` dispatch. Where the import can't attribute the table (e.g. field 354) it writes
  no rows and the fork falls back to one `[player] spawn`. `--verbatim` carries it byte-true.

### Audit corrections & doc-refresh items

**`[startup]`/`[party]`/`[[on_entry]]` on a 0x06-jump-table donor WORKS.**

A prepend (`rel_off==0`) is exempt from the jump-table refusal (`eb/edit.py` `insert_in_function` — the check
only fires on a *mid-function* insert; its docstring explains why a prepend is always safe).

FIXED (kit 0.9.99): the `_field_load_inject` docstring + BuildError message + `content/party.py`'s
`inject_party` docstring no longer claim prepending fails on a jump-table donor or cite "field 100" —
they now say a prepend is always safe (the levers all prepend / append-activate) and the guard is a
*defensive* net for a hypothetical future mid-function field-load insert.

**Battle BGM (#6) — fully closed (random prefill + scripted carry), in-game proven.**

Auto-detection LANDED for random encounters: `import` auto-detects the donor's battle song
(`battle_bgm.py` reads the install's `BtlEncountBgmMetaData.txt` `(field, scene) -> song` map LIVE,
provenance-clean) and prefills `[encounter] battle_music`; the build reproduces it via the scene-keyed
`Music:` BattlePatch line (`FF9SndMetaData.BtlBgmPatcherMapper`, which wins over the lost
`(fldMapNo, scene)` lookup a mint can't satisfy). EMPIRICAL FINDING (kit 0.9.99): every one of the game's
~101 *random*-encounter fields maps to song `0` (the standard Battle Theme), so the prefill is
correctness / future-proofing, not a behavior change for existing forks.

The scripted-battle carry, CLOSED (kit 0.9.101): the SPECIAL battle themes (e.g. song `35`) belong to
~30 *scripted*-battle fields (a `Battle(0x2A)` op, scene at `imm(1)`, NO `SetRandomBattles`) — a
`--verbatim` fork carries the `Battle` op, and without the carry the boss theme was lost on the custom
`fldMapNo`. `eventscan.scan_battle_scenes` decodes the donor's `Battle(0x2A)`/`BattleEx(0x8C)` scenes
(scene = `btlId & 0x7FFF`, engine `EventEngine.DoEventCode.cs` `ENCOUNT` case → `SetBattleScene`); `import --verbatim` looks each up in the BGM map
and auto-emits `[[battle_bgm]] scene=N song=M` for the NON-zero (boss/special) songs; the build emits a
scene-keyed `Music:` line per pair (deduped — `BtlBgmPatcherMapper` is scene-keyed + mod-global). Song 0
is skipped (= the build default + would override the scene globally for nothing), so random encounters
(all song 0) add no lines.

IN-GAME PROVEN: a `--verbatim` fork of `EVT_GIZ_BOSS` (field 707, Gizamaluke / Sacred Room) →
`[[battle_bgm]] scene=326 song=35` → `Battle: 326 / Music: 35`; deployed to slot 30050
(`FF9CustomMap-bt`), the Gizamaluke fight plays the **boss battle theme** (song 35), not the normal
battle theme — confirmed by ear in-game. (Offline-proven first on `import 656 --verbatim` =
KUINA_KM_SWP/Marsh, scene 330 → 35.)

**LANDED — engine walkmesh hotfixes lost on a mint (`walkmesh_hotfixes.py` + `content/walkmesh_hotfix.py`,
kit 0.9.97).**

A handful of fields rely on a hardcoded `BGI_triSetActive` keyed on the real `fldMapNo` (toggles a
walkmesh triangle's walkable bit); a fork runs at a custom id, so the `mapNo==<real id>` guard is false
and the hotfix never fires. The catalog classifies all ~11 fields (from `FieldMap.cs` / `DoEventCode.cs` /
`turnOffTriManually.cs`) into two classes: **LOAD-TIME unconditional** (Gulug 2356, L.Castle 2161,
I.Castle 2507) → **AUTO-reproduced** — `import` emits `[field] walkmesh_tri_toggles` and the build
prepends `EnablePathTriangle(tri, state)` (opcode 0x9A == the engine's `BGI_triSetActive`) to Main_Init
(the `.bgi` stays byte-verbatim); and **EVENT-CODE / DYNAMIC** (Daguerreo 2803 — tracks `gEventGlobal`
var 761060 — Treno 900, Dali 450, Fossil Roo 1421, 1753/1606/1900/1455) which key on runtime
position/sid/story-var state, so they're **flagged** by `fork-report` ("Walkmesh fix: lost on a mint →
fork in-place") rather than auto-applied.

Refines #14's "verbatim is the answer": even a verbatim fork at a remapped id loses these; the load-time
subset is now reproduced, the dynamic ones steer to fork-in-place.

**UPDATE — the fork-gate engine now fires most of these itself.** The custom engine routes a gate through
`EffectiveFieldId`, which resolves a fork's id to its donor through the fork's ForkDonorPatch row. s29 does
this for 2507, s30 for every DoEventCode gate (450, 1421, 1753, 1606, and the RunScript arms of 900/2803),
and s65 for 2161. On a fork that records its donor (`--native`, `--verbatim`, `--editable`, a plain BG-borrow
`import`, every campaign member) those hotfixes are the engine's job, and `import` no longer prepends 2161's toggle. It used to, so forks
got tri 69 twice. That was redundant, not harmful, because `BGI_triSetActive` sets the bit absolutely. What still
needs the kit: 2356 (a raw gate, so the kit prepends it everywhere), a fork whose donor id did not resolve (no
row, so it keeps the 2161 prepend and loses 2507), and anything in `turnOffTriManually.cs` (1900, 1455, the other
halves of 900/2803), which stays lost on a mint. `walkmesh_hotfixes.py` records each gate's state, and
`tests/test_walkmesh_hotfix.py` checks it against `memoria-patches/`.

`--editable` began recording `[field] source_field` late: before that it wrote no donor, so it got no row and
2507's delayed hotfix was lost on it (no prepend can time it). The row also switches on the rest of the
EffectiveFieldId suite for an editable fork. Those gates key on the donor's walkmesh tri ids and object uids, which
hold until you reshape `walkmesh.obj`. The name-keyed overlay offsets (s31 `FieldMapExtraOffset.SetOffset`) sit
on the `.bgs` load path, which an editable `.bgx` scene never takes, so its re-sliced layers are not mis-offset.

A plain BG-borrow `import` records `[field] source_field` too, and for the same reason: before it did, a
standalone borrow got no row while the same borrow as a campaign member got one from `plan.members`, so the two
disagreed. A borrow runs on the donor's own `.bgs`/`.bgi` under the donor's FBG name, so the name-keyed gates
(s31/s32) already resolved without the row; the row changes only the id-keyed ones. 2161's tri 69 (lost outright
on a borrow before: no row and no prepend) and 2507's delayed pass now fire, and the in-field menu LOCATION
shows the donor's place name where it read blank (`[field] location = "…"` still overrides it); harness-proven
on a 2507 borrow (`studies/fork-walkmesh-hotfix/`). The borrow path also writes the same walkmesh-hotfix line as
the other imports, so a borrow of 2356 (a raw gate no row can fire) gets the kit's prepend. It used to write
none, and 2356's hotfix was lost on a borrow; the prepend lands on exactly the donor's tris, since a borrow runs
on the donor's own `.bgi`.

2507's delayed pass also detaches every actor that is not yet flagged as the player. It used to catch the
player of a kit-built fork (`--native`, `--editable`, BG-borrow), who could then walk off the walkway. The kit
template's player Init had its stale sound ops zero-filled, and each 0x00 is a one-tick yield, so it only became
the player ~1.6 s in. The build now jumps over those ops, so the kit player binds on its first tick, like the
real one, and the pass skips it (`content.npc.neutralize_player_audio_cruft`; harness-proven,
`studies/fork-walkmesh-hotfix/`). `--verbatim` forks run the real script and were never affected.

IN-GAME PROVEN by A/B (Gulug 2356): two identical native forks — id 30003 *with* the toggle, id 30004
*without* — teleporting to the deactivated-patch EDGE (−543,1667), ~120u from the chest (beyond its
collision reach), is **STUCK with the toggle and FREE without it**. So the prepended `EnablePathTriangle`
is what blocks that floor, not the co-located treasure-chest prop (entry 5, `GEO_ACC_F0_TBX` @
(−426,1664)); the patch extends ~120u around the chest, so it blocks *more* than the chest's collision —
the hotfix is not redundant. (Notes: the engine's "Red Dragon bursting through wall" comment names the
*room*, not the tris' job; a co-located created object's `CreateObject` registers walkmesh collision
(`BGI_charSetActive`) and can mask the toggle at the patch *center* — isolate it at the edge; the A/B
isolation is what proves it.)

**Mognet/Chocobo-Paradise world-map alternate-form STATE (bits 815/814) is BROUGHT-IN.**

`WorldConfiguration.cs` `UsePlaceAlternateForm` is a pure `gEventGlobal` byte read (NOT id-gated), so
`[startup] flags=[{flag=815}]` reproduces it; only the achievement-WRITE paths
(`DigUpKupo fldMapNo==1421`, ATE80) are id-blocked. `lint` warns on that preset ("writes story flag 815, inside
FF9's reserved 'mognet_central_discovered' region"). Expect the warning here: the preset deliberately writes the
real engine bit, which is the point. Don't move it to a safe-band flag, or the world map never reads it.
