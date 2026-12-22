---
name: authoring-ff9-field-scripts
description: Author or edit a field's `.eb` bytecode and event logic -- the engine substrate shared by novel fields, fork edits, and chocobo lanes. Use when running `logic-map`/`logic-add`/`logic-edit`/`lint-eb`/`disasm`, adding story flags, gateways/warps, chests/events, encounters, dialogue choices, cutscenes, ATEs, ladders, jumps, savepoints, moving platforms, or orbiting/bobbing/spinning props (`[[prop]] motion`); authoring looping actor AI (patrols, chases, wander, waves, spawn pools, seeded dice rolls, walkmesh-floor sensors) via the `[behavior]` TOML block and `behavior compile|lint|view` -- the behavior-tree compiler, designer trees compiled to pure `.eb`; or debugging a softlock, per-frame IndexOutOfRange log-spam, a `0x2A`-Battle-instead-of-warp crash, or a story flag that will not persist. Covers the `Battle 0x2A` vs `Field 0x2B` trap, GLOB-vs-MAP flag persistence and the >=8712 safe band, and region tags 2/3/10. This owns AUTHORING `gEventGlobal` flags in an `.eb`; for a save file's flags/items/stats see `editing-ff9-items-and-saves`; for camera/walkmesh/art see `authoring-ff9-scenes`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Authoring FF9 Field Scripts

`.eb` is the shared engine substrate: novel fields, fork edits, and chocobo lanes all compile down to it. Author it in Python via the kit — never Hades Workshop (HW entry-adds corrupt the file; see brief §8). Runtime always loads the compiled `.eb` (no text→.eb path); per-language `.eb` are NOT language-identical (only 238/818 stock fields match; window operands, pacing, voice ids differ; 94 differ in length — `studies/eb-roundtrip/FINDINGS.md`) → locate every edit structurally in EACH language's own file and assert its bytes there; never reuse a `us` offset. Verbatim forks ship each language its own donor `.eb`. Verify every edit with `disasm` before deploy.

Wikilinks like `[[project-ff9-...]]` below are inert read-this pointers: open that file in the project memory store (`~/.claude/projects/C--gd-Dream-World-IX/memory/`).

## .eb format at a glance

Format: 44B header + 84B PSX name → entry table at offset **128** (10 slots × 8B); a function's `fpos` is measured from `entryStart+2`; 2-byte opcodes are prefixed `0xFF`. Full format + opcode detail → `references/eb-opcodes.md` (which names `ff9mapkit/ff9mapkit/eb/_optables.py` as the authoritative source — never fork it).

## Opcode traps (the crash list)

Opcode traps worth memorizing: **`Battle = 0x2A`** (NOT PreloadField — encoding a warp as 0x2A starts a battle on a bad scene id → crash/black); real `PreloadField = 0xFD` is a no-op HINT on Steam; `Field = 0x2B` is the real warp; **`0x01` is an undocumented unconditional JMP** (don't overwrite a Wait that sits right after it — the activation is skipped). Camera/scroll mechanics: **`SETCAM = 0x7E`** (switch active camera), **`BGCACTIVE = 0x71`** (enable scroll / camera-services). **THE OBJECT-INIT GATE LAW:** an object's Init must NEVER return before `SetModel` -- a passing gate loads the object permanently HIDDEN (interactable, unrendered; 18688 stock inits, zero early returns). Story-gate the `InitObject` CALL SITE in Main_Init instead (`region.guarded_call`; the invisible-innkeeper bisect -> the stolen-ember memory).

## Expression sub-language

Opcode `0x05` + a `0x7F`-terminated RPN stack; var token byte = `0xC0 | (type<<2) | source`. `B_SYSVAR=0x7A` (code 9 = `GetChoose`, reads the picked choice row); `GetItemCount` = expr fn `0x64`. Reusable for chests/levers/choices. Detail → `references/eb-opcodes.md`.

## Flag persistence: GLOB vs MAP

A var's **source** decides persistence: **GLOB (src 0, `0xC4`) = save-backed `gEventGlobal`** (2048 bytes, persists across field reloads + saves) vs **MAP (src 1, `0xC5`) = per-field, WIPED on every field load.** HW naming is INVERTED. `EventContext.mapvar` is only 80 bytes → a high MAP index is out-of-bounds = hard crash. A MAP Int16 index is a **byte offset** (I16[k] = bytes k..k+1), so two live Int16s sit ≥2 apart. Kit Int16s: 0/2/4/6 Init position scratch, 2 ladder, 68 signal guard, 70-76 platform. `tests/test_mapvar_layout.py` checks the layout. Use GLOB for chests / story flags / cutscene-once; safe band = bit >= 8712 (8512-8711 = stock read-mail payload; 8376-8511 = the Mognet lock band); indices > 0xFF need the long-index token encoding. A `once=true` event/cutscene won't replay for testing once its flag is set → use ~ → Flags → reset (or `once=false` / a fresh New Game). Detail → `references/flags.md`.

## Regions & gateways

Region tag 2 = tread (every frame in the quad), tag 3 = press-to-interact (func MUST be >= 9 bytes or per-frame IndexOutOfRange log-spam), tag 10 = Main_Reinit. Triggers fire only when `usercontrol == 1`; polygon point ORDER sets the exit walk-out direction; `IsInQuad` tests a fan of consecutive vertex-triplets (collinear = dead zone — use a convex quad with the last vertex DOUBLED); a field→field warp MUST fade to black BEFORE `Field()`. Detail (incl. region arming + the >2-region silent-arming bug) → `references/regions-encounters.md`.

## Encounters & the after-battle fix

A field cloned from a cutscene field needs an entry-0 tag-10 Main_Reinit or it softlocks after battle (`EnterBattleEnd` suspends objects; nothing resumes them). BattlePatch `Music:` = the akao **song-play id** (0 = Battle Theme), NOT a file number; field BGM = `RunSoundCode(0, <song id>)`. Detail → `references/regions-encounters.md`.

## Cutscene choreography rules

Actor choreography runs in the NPC's **LOOP (tag 1), not its Init (tag 0)** — Init runs at `state == 2` where `ProcessAnime` never advances `animFrame` (transform moves, skeleton freezes). A warm-up `Wait(~30)` before the first actor command; `SetWalkTurnSpeed(255)` before walks (else orbit/softlock); **never `WaitTurn`/`WaitAnimation` on a player-cloned NPC** (softlock — instant turns + a fixed `Wait(40)`); `MoveInstantXZY` args are `(worldX, −worldY, worldZ)` + `SetPathing(1)` after. Read `[[project-ff9-cutscene-multiactor]]` (conductor model for multi-actor scenes).

## Dialogue, choices, ladders, jumps, savepoints, ATEs, platforms

- **Dialogue + choices** — speaker tags, auto-wrap, NPC/zone choices, flag-gated rows → `ff9mapkit/docs/DIALOGUE.md`.
- **Ladders** — navigable vertical/slant/bent shapes, floor/gateway/worldmap tops, re-entry → the "NAVIGABLE LADDER" section of `[[project-ff9-eb-script-tooling]]`.
- **Jumps** — ladder mechanism minus the climb loop → `[[project-ff9-jump-navigation]]`.
- **Savepoints** — synthesized `Menu(4,0)` + region → `ff9mapkit/docs/SAVEPOINT.md` + `[[project-ff9-savepoint]]`.
- **ATEs** — both flavors (optional blue menu + grey unskippable) → `ff9mapkit/docs/ATE_SYSTEM.md` + `[[project-ff9-ate-system]]`.
- **Moving platforms / elevators** — advanced interactables: `--verbatim` carries them; a declarative `[[platform]]` block is the frontier → `[[project-ff9-moving-platforms-elevators]]`.
- **Computed prop motion (`[[prop]] motion`)** — orbit / shuttle / bob / spin / swing. ONE code-entry daemon per field (`content/motion.py`): a prelude zeroes its clocks, then each tick runs 0xAD `MoveInstantXZYEx` + 0x87 `TurnInstantEx` per mover from `B_SIN2`/`B_COS2` on angles masked into [0, 4095] (so `motion.pose` predicts every tick exactly), advances the clocks, `Wait(1)`, JMP. **THE ORDER LAW:** its `InitCode` sits in Main_Init after every mover's `InitObject`, proved by dominance on the FINAL bytes (`motion.arming_problems`; `insert_in_function` fixes straddling jumps, so the insert alone proves nothing). Objects first run the frame after creation, in creation order, so each mover's straight-line Init finishes before tick 0. That is why there are no ready bits (the daemon reads nothing but its own locals — nothing to latch on) and no `IsMovementEnabled` latch (it would freeze props through every entry cutscene). State = private `Instance.Int16` clocks at byte offsets 0, 2, … — no flag, Map or Global lane. Novel fields only: 0xAD's 1207/2456 and 0x87's 103/2456 branches dereference a code entry's null `actor` under a donor id, 0x87 remaps on 504 (forks = rung 2). → `ff9mapkit/docs/FORMAT.md` § Computed motion + `studies/sine-kit/PLAN.md`.

## Behavior trees -- the compiled actor-AI surface (`[behavior]`)

Do NOT hand-roll a looping NPC-AI referee in raw `.eb` any more. The `[behavior]` TOML block is a behavior-tree compiler whose target IS the bytecode this skill owns: designer trees (priority branches, `when` conditions, `do` actions — patrol/march/chase/wander/flee/hold, mutual combat with HP + deaths, alarms and shift clocks, pooled spawn-at-your-feet reinforcements, a wave clock with `timer=`/`battle=`, and data tables/counters/schedules) compile to pure field bytecode. Zero DLL, stock Memoria, hot-reloads and resets like any other field content. A normal `ff9mapkit build` compiles and installs it — there is no separate step; the CLI verbs are inspection tools: `behavior compile <field.toml>` (dry-compile + report), `behavior lint` (static checks + a walkability SWEEP of every referenced route and admitted pursuit line), `behavior view` (compile + disassemble every generated body).

Canonical doc → **`ff9mapkit/docs/BEHAVIOR.md`** (+ `FORMAT.md` §`[behavior]` for the keys). BEHAVIOR.md deliberately defers the placement/route half to the **`laying-out-ff9-fields`** skill — read that one before choosing marker coordinates or route legs, because `lint`'s sweep only tells you a leg is jammed, not where it should have gone. Memory (link only, read on demand): `[[project-ff9-behavior-trees]]` (the compiler charter + its invariants) and `[[project-ff9-fort-condor-rts]]` (the underlying `.eb` unit-AI laws — player-ref eval, sync-walk, the referee model — READ before any looping actor-AI work).

⚠ **Freshness caveat:** this surface landed 2026-07-24 and is still moving — the productized `[behavior]` TOML lane and the pooled-unit/wave rungs are playtest-proven, and so is the data-table layer (tables / counters / schedules on the `0xD3` VECTOR indexing dividend — bench 30415 "BTTABLE", in-game proven over 3 rounds). Vectors are save-persisted (Memoria extra file only) and the kit RE-SEEDS every table at `Main_Init` by design — EXCEPT a `persist = true` table (explicit `id` in 6000000..6999999), which is guarded instead and survives field entry + save/load; see BEHAVIOR.md § Persistent tables and `studies/persistent-tables/PLAN.md`. **Randomness:** a stock `wander` rolls the engine RNG (unseeded, re-rolled by any reload); a `[[behavior.stream]]` drawn by a branch `roll` (or `wander` with `seed = N`) is a SEEDED stream whose draws the build prints in advance — a roll must ride the edge idiom (a public flag its branch requires and clears), and `persist = true` makes a reload unable to re-roll; see BEHAVIOR.md § Roll streams and `studies/roll-stream/PLAN.md`. **Walkmesh floors:** `on_floor` / `same_floor` / `other_floor` (and HUD `floor:<who>`) read the engine's `B_BGIFLOOR` into per-tick mirrors — never put `B_BGIFLOOR`/`B_BGIID` in a condition `expr` (refused), the player is `B_PTR(250)` not `const(0)` (= Main, −1 forever), −1 is UNKNOWN and never a floor, and `Invert` of a sensor is refused; see BEHAVIOR.md § Floors and `studies/walkmesh-sensor/PLAN.md`. Treat the docs as current-but-unsettled; verify against `ff9mapkit/docs/BEHAVIOR.md` and the memory files rather than assuming a stable contract.

## Editing a verbatim fork's .eb in place

`logic-map` (decode/read the entangled script), `lint-eb` (validate), `logic-edit`/`logic-add` (edit/add in place — the whole EDIT tier is in-game proven). Read `[[project-ff9-field-logic-map]]`; for the fork workflow itself see the `forking-ff9-fields` skill.

## Additional resources

- Staging a written scene of an original zone (marks, triggers, walks, poses, boss scenes, the replay that proves it): `writing-ff9-zone-stories`.
- Docs (Layer 3): `ff9mapkit/docs/FORMAT.md` (field.toml schema), `DIALOGUE.md`, `ATE_SYSTEM.md`, `SAVEPOINT.md`, `BEHAVIOR.md` (the `[behavior]` tree surface), `GLOBAL_RESOURCES.md`.
- Memory (Layer 2): `[[project-ff9-eb-script-tooling]]` (the `.eb` bible), `[[project-ff9-story-flags]]` (incl. flag scopes), `[[project-ff9-gateway-regions]]` (incl. region arming), `[[project-ff9-encounters]]` (incl. the song-0 fork battle-BGM fix), `[[project-ff9-moving-platforms-elevators]]`, `[[project-ff9-behavior-trees]]`, `[[project-ff9-fort-condor-rts]]`.
- Sibling skill: `laying-out-ff9-fields` — axes/cardinals/facing/scale + the offline layout probe. Read it BEFORE placing any content or route marker, and before narrating a direction.
