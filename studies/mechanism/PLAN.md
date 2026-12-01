# `[[mechanism]]` -- levers, lamps and bells that change the room

Board item #2 of [`../untapped-features/BOARD.md`](../untapped-features/BOARD.md). A switch that changes the room
VISIBLY (tile overlays shown / hidden; on a `--native` fork the donor's tile animation) and PHYSICALLY (walkmesh
triangles opened / closed), sets a save flag, and keeps the end state on every later entry. Before this the kit had
no way to author one: `[field] walkmesh_tri_toggles` is a load-time hotfix, `[[gauge]]` owns its own overlays, and a
native fork booted with every door the donor's script had shut standing open (704's bell door is walkable at boot).

Code: `ff9mapkit/ff9mapkit/content/mechanism.py` (the emitters) and the `[[mechanism]]` section of `build.py`
(validate / resolve / lint / wiring). Tests: `ff9mapkit/tests/test_mechanism.py`. Spec: `docs/FORMAT.md`.

## What the engine does (Memoria source, read; cites are Assembly-CSharp)

| op | operands | effect | out of range |
|---|---|---|---|
| 0x5B ShowTile | overlay u8, on u8 | overlay Active flag + `SetActive` (FieldMap.cs:881) | **throws** |
| 0x65 RunTileAnimationEx | anim, first, last | plays first..last once, then **holds `last`** visible (FieldMap.cs:1079, 1548-1558); last < first flips the rate | throws (after play started) |
| 0x61 SetTileAnimationSpeed | anim u8, rate i16 | 256 = a frame a tick; negative plays backwards | -- |
| 0xE7 SetTileAnimationFrame | anim, frame | shows only that frame's overlay, stops the animation | frame 255 hides every frame |
| 0xCA ResetTileAnimation | anim, showFirst | stops; `(a, 0)` hides every frame, `(a, 1)` shows frame 0 | -- |
| 0x9A EnablePathTriangle | tri u16, on u8 | bit 0 of the shared BGI triangle + the CURRENT camera's copy (WalkMesh.cs:1041) | **throws** |
| 0xCB EnablePath | floor, on | every triangle of the floor | silent no-op |

- **Everything resets on every field load** -- ~ Reload, the return from a battle, a save load. `LoadFieldMap` builds a
  new BGSCENE_DEF / BGI_DEF / WalkMesh and `BG_init` resets every animation to single-frame at 256 with frame 0's
  overlay on. Only gEventGlobal survives (MAP vars survive a battle, not a reload). So the end state must be REPLAYED in
  Main_Init AND Main_Reinit, from a save flag.
- The scene loads with every overlay visible (a `.bgx` has no hidden-at-load key; a `.bgs` does, per overlay) and every
  triangle open. A replay therefore only HIDES and CLOSES.
- A per-camera triangle list is built lazily per camera, starting all-open, and a triangle op reaches only the current
  camera's. Walking reads the shared table (stays right); PathTo and click-to-move read the copy. Single-camera fields
  are unaffected; multi-camera gets a lint, and its own bench before it is claimed.

## The stock census (`census.py` over the 817 HW exports; `closed_loops.json`)

81 closed loops (a flag written at runtime that also gates Main_Init tile / path ops) in 44 fields; 57 of the 61 whose
field has a Main_Reinit replay there too, and every battle-capable field has one (245/245). Init closes triangles 267
times and opens 4. Writes are `=` 74, `^=` 4 (Fossil Roo's toggles). Three shapes cover the families:

- **A animate-open** (704, 702/703, 302-304, 2508): lock, sound, `RunTileAnimationEx(a, 0, last)` + speed, set the flag,
  open the path. Replay: unsolved closes the path; solved sets the end frame directly (`ResetTileAnimation(a, 0)` when
  the last frame is the open doorway -- 704).
- **B swap** (the Desert Palace family 2213-2222, 1421, 2361): a `ShowTile` set + a floor.
- **C toggle** (1418-1420): flag `^= 1`, forward `(0, last)` at +r, back `(last, 0)` at -r; replay by `ShowTile`.

Left out of v1: the exit-door animation with no state (351), the crank counter (2351), the timer collapse (2710), the
tile flashes (2714).

### Goldens

- **704 Gizamaluke/Bell Room** (test2_188.txt). Replay, identical in Init :133-140 and Reinit :207-214:
  `if !3827 { EnablePathTriangle(212, 0) }`, `if 3827 { ResetTileAnimation(0, 0); ResetTileAnimation(1, 0) }` (plus
  map byte 31 = 2, which hides the bell tiles 20-22 through Code1_Loop). The ring: sound 1312, `RunTileAnimationEx(0,0,4)`
  + speed 256, the same for anim 1, ..., `set 3827 = 1`, `EnablePathTriangle(212, 1)` last.
- **302 Ice Cavern/Ice Path** (test2_82.txt): melt (`RunTileAnimationEx(0,0,4)` speed 96, `Wait(6)`,
  `ResetTileAnimation(0,0)`), `EnablePath(1,1)` then re-close triangle 192; the trigger region exists only unsolved.
- **1418 Fossil Roo switch** (test2_402.txt): forward / reverse animation at +-80, `3239 ^= 1` after it; replay by
  `ShowTile(0/4, ...)`.

## The design (shipped, offline)

- `[[mechanism]]` rows (a CLOSED key set): `name`, `flag` (a save bit; a `[[flag]]` name or an index), `mode` once /
  toggle, `zone` (its own locked press region), `bubble` (needs the zone), `show` / `hide` (layer images on a novel /
  editable field, overlay indices anywhere), `anim` (native only: `{ index, range, speed 1-256, settle }`), `open` /
  `close` (`floor` / `zone` pickers as `[[surface]]`, or `tris`), `sfx`. A `[[choice]]` or `[ate]` option
  `mechanism = "<name>"` pulls it.
- **The replay** (`mechanism.replay_block`): `if (flag) <ON> else <OFF>`, drawn against the scene's LOAD state
  (`Mechanism.load_hidden`): a novel .bgx loads every overlay visible, a .bgs each overlay's Active bit plus every
  animation's frame 0 (`bgs.overlays_visible_at_load`; 704 ships 23 of its 45 overlays hidden), a BG-borrow is unknown
  -> both ways. A state hides what loads visible and shows what loads hidden (2214's solved branch shows 20-22; 1418
  sets both ways). Triangles only close (every one loads walkable). ON rests each animation (`"last"` ->
  `SetTileAnimationFrame(a, last)`; `"hidden"` -> `ResetTileAnimation(a, 0)`); OFF on frame 0 emits nothing. Prepended
  to Main_Init BEFORE `_apply_startup` in build order (a later offset-0 prepend runs first), so it reads the flag after
  `[startup]` presets it; on a field with a battle source, in the after-battle handler behind `Wait(2)`, as 704 / 302 do.
- **The pull** (`mechanism.fire_body`, inside the press handler's lock or the option): sound, close first, the animation
  with its rate SIGNED by direction (SetTileAnimationSpeed overwrites the flip RunTileAnimationEx makes; stock pairs
  (4,0) with -80), a Wait of `ceil(frames*256/speed)*hold + 1` ticks (+1 per extra animation: a stop marker ends that
  tick's service early) chunked at 254 (EBin.wait clamps 255 to 254), the `settle` frame applied (302: Wait +
  ResetTileAnimation), tiles both ways, open last, flag. A toggle's way back mirrors it with the animation reversed.
  THE STALE STOP MARKER: RunTileAnimationEx writes -1 into its end frame's hold and only a landing consumes it; the
  booster (frame counts %3 step at 2/3 rate), an off-camera animation or a settle op ending the Wait first leaves it, and
  the next play through it stops at once. So every play first restores both endpoints' holds with the donor's own values
  (`SetTileAnimationPause`, 0x63). A `once` zone RETIRES: its quad is defined only while the flag is clear
  (`region.gated_set_region`), its "!" returns before the Bubble once the flag is set, and the pull ends with
  `if (flag) TerminateEntry(255)` after its EnableMove -- the zone-[[choice]] lever's shape (1f7789bcb) -- so the
  engine's own Steam "!" over the still-defined quad goes too. Triangles a donor walkmesh ships CLOSED (404, 2930) are
  `load_closed` and are opened in the state that wants them walkable.
- **Every index is checked at build** (the engine checks none): overlays against the layer count / the native .bgs /
  `[field] borrow_scene_counts` (required for an index on a borrow); triangles against the built walkmesh; animation
  index, every frame of the range and a frame `settle` against the .bgs frame list (`bgs.parse_anim_frames`); speed
  1-256 (faster can step over the stop marker -- the animation never stops). Verbatim forks are refused. `walkmesh
  verify` / `lint` report a refused index as an error.
- **Lints**: a spawn / arrival / NPC on a triangle a MECHANISM closes in either state (a door strip is not blamed); the
  press zone on triangles closed while it can be pulled (once: the OFF state); a picker that picks nothing; a stock
  save bit (right only with its stock meaning); a reserved-band flag (`lint_flag_bands`); two mechanisms on one flag,
  and another writer of the flag (`lint_logic`); a pulled mechanism counts as its flag's setter; on a native fork a
  `hide` overlay the donor loads hidden and a toggle animation whose donor shows more than its first frame; a
  multi-camera field (the toml's cameras or the .bgs cameraCount).

Known gaps: the cutscene stall check does not yet know which triangles a mechanism holds closed; `anim` on a novel
`.bgx` (its own ANIMATION blocks) is not offered; multi-camera is warned, not handled.

## Rungs

### Rung 0 -- a novel bench (30965 MECH0 + 30966 MECH0C calibration)

Single camera, three lanes. West: a bridge band closed until the lever is pulled. Middle: the same band, never touched
(the reach control). East: the lever zone. Two overlays carry the state (stock 704's 42/43 shape) so a missing replay
is visible in both directions: cyan `gap` (shown while OFF), a NARROWER magenta `bridge_strip` drawn in front (shown while ON -- both at once read as a cyan rim round magenta, so neither forgotten hide can pass for a clean state), plus a yellow `witness`
always on. The gap triangles are picked by zone at build. `[encounter] scene = 67` for the after-battle handler; HUD
rows PTRI (`B_PTR(250) B_BGIID`) and the flag.

| # | measures | fails when |
|---|---|---|
| P1 | deployed .bgi == resolve_walkmesh; the mechanism's triangles == the west band's; none holds the spawn or the lever zone | a re-pointed pick |
| P2 | Main_Init and tag 10 carry the replay; the pull carries the ops + flag | the build drops a replay |
| P3 | yellow present on arrival; a repeat shot sets each hue's noise floor | the instrument cannot see |
| A0 | flag 0, cyan present, magenta absent | the Init gate is wrong |
| A1 | push up the west lane: PTRI never in the gap, max z short of the band | the gap is not closed |
| A2 | the same push up the middle lane crosses | no reach: A1 proved nothing |
| A3 | "Leave it": flag stays 0 | the decline is destructive |
| B1 | "Pull": flag 1, magenta present, cyan absent | a runtime tile op is missing |
| B2 | the west push crosses | the runtime open is missing |
| C1 | stand off spawn, re-warp, proven reload: flag 1, magenta only, push crosses | Init does not replay ON |
| C2 | flag 0 by hand, re-warp: cyan only, push blocked | Init's gate is one-way |
| D1 | ON: battle + flee: magenta only, push crosses | Reinit loses ON |
| D2 | fresh party, OFF: battle + flee: cyan only, push blocked | Reinit loses OFF (the gap reopens free) |

Calibration (30966): the same field built with Main_Init closing the gap UNCONDITIONALLY and no Reinit replay.
CAL-C1 and CAL-D2 must red; a green calibration check means its main check proved nothing.

### Rung 1 -- a `--native` fork of 704 (30967 once; 30968 plain control; 30969 cut-wait toggle; 30970 its calibration)

The fork today boots with the bell door walkable (the built `.eb` has no tile or triangle op). The carried door keys on
stock bit **3827** (its region warps once it is set), so the lever must set 3827 -- a stock bit, given as an index.
Mechanism (`rung1_deploy.py`): `anim = [{ index = 0, range = [0, 4], settle = "hidden" }, { index = 1, range = [0, 4],
settle = "hidden" }]`, `hide = [20]` (the bell: animation 4's frame 0, the only one of its frames 20-22 the donor shows
at load -- stock hides all three and resets animation 4 once rung, the same picture on 704's load state), `open =
{ tris = [212] }`, `sfx = 1312`; the lever zone x 350..650, z 1250..1550 (triangles 145/166/164/201): SOUTH of the
entrance-510 arrival (506, 1669), so arrival shots carry no "!", and clear of region 7.

- 30969 is the same door as a TOGGLE with no bubble and every Wait CUT to 2 ticks (the play needs 6): the ON play's
  settle op beats its stop marker, leaving -1 on frame 4 -- what the booster or an off-camera animation does. The
  endpoint-hold reset must clear it. 30970 is 30969 WITHOUT the reset (the calibration; both swaps are in-process, for
  their deploy only).
- SHOTS ONLY FROM DETERMINISTIC SPOTS (the 704 camera follows the player; a 10-30u walk offset moves a whole-frame diff
  5-25, the door ~0.4): straight after the arrival, or at the press spot (500, 1500) reached by the same walk from it,
  with the noise floor taken the same way.
- R1-0 (30968): push north from (507, 1650) reaches triangle 212 with the flag clear -- the defect exists, the
  instrument sees it.
- R1-1: on 30967 before the pull, the same push never reaches 212.
- R1-2: Confirm in the lever zone (only if he stands in it): 3827 reads 1.
- R1-3: push north: `field_id` becomes 706 (the triangle opened AND the carried door honoured 3827).
- R1-4: reload: the arrival shot differs from the pre-pull one past the noise floor. R1-5: battle + flee from the
  arrival (no walking): the shot matches the post-pull one, and the push exits.
- R1-T1..T3 (30969): pull -> the door changes; pull -> it plays BACK shut (closer to the before shot than halfway to
  ON) and the push is blocked; pull -> open again. CAL-T2 (30970): the way back must come out WRONG.
- The look of the door animation and the spent zone losing its "!" are the owner's eye. Known: animation 1's last frame
  (overlay 9, a door wing) is NOT empty -- stock's ring leaves it showing for the rest of the visit and only stock's
  reload hides it; `settle = "hidden"` makes the kit's moment-after-the-pull match stock's RE-ENTRY look instead. And
  the bell (overlay 20) hides after the door has moved; stock hides it as the door starts. Both are the owner's call.
- Do NOT press Confirm at either shut bell door (z >= 1828): the carried region's SpeakBTN locks control and hands off to
  a Zidane_Loop the fork does not carry -- a pre-existing [[gateway_carry]] softlock, not this feature.

Compare fork to fork only: the fork also drops the room's other replays (3816's overlays 42/43, the west door).

## Status

- Offline: shipped on `claude/untapped-game-aspects-5e98e6` -- emitters, validate / resolve / lints, Main_Init +
  after-battle wiring, the choice option, the schema stub, FORMAT / CHANGELOG. `test_mechanism.py` is mutation-checked
  (14 mutations, each caught: the fire order, the wait, the replay showing, a toggle retiring, the replay playing the
  animation, no Reinit replay, no triangle / overlay range check, a blind lint, the validate wire, the replay before
  `[startup]`, the press zone, the choice wire).
- Two adversarial review rounds (the emitted bytes run through an engine simulation over 3408 cases; validation /
  lint fuzzing; a byte-identity check that 29 builds without a mechanism are unchanged; mutation checks) fixed: the
  reversed-range rate sign, the speed cap, the Wait chunking, the stale stop marker, the donor scene's load state
  (overlays AND triangles), the pull-vs-replay order, the frame-range checks, the closed key set, the [ate] / no-rows
  option lanes, a once zone that never retired, and the lint gaps (refused indices, door strips, stacked floors, zone
  overlap, chained levers, campaign producers, more flag writers).
- In-game: **rung 0 PROVEN 24/24** (`.harness-runs/20261128-022844-mech-rung0-r2`): P1-P3, A0-A3, B1-B2, C1-C2,
  D1-D2, X all green, and BOTH calibrations red as designed -- CAL-C1 (no flag read on entry) came back cyan + blocked
  with the flag set; CAL-D2 (no after-battle replay) came back cyan 10225 + magenta 10413 with the gap open: the
  narrower-strip art made "both showing" its own signature, exactly the failure the first art could not see. The
  first run stopped at A3 on a harness quirk (the bench's own HUD window blocks `interact()`; the lever is pressed
  directly now).
- In-game: **rung 1 PROVEN 13/13** (`.harness-runs/20261128-023342-mech-rung1`) on the stock 704 door: the plain fork
  walks onto triangle 212 (R1-0, the defect); the lever fork blocks it (R1-1), Confirm sets 3827 (R1-2), the push then
  exits to 706 (R1-3); a reload's arrival shot differs 0.272 from the pre-pull one vs a 0.016 noise floor (R1-4); after
  a battle it matches the post-pull shot (0.148 vs 0.403) and still exits (R1-5). The cut-wait TOGGLE (30969): the way
  back plays shut despite the stale marker (d(before, back) 0.051 vs d(before, ON) 0.256), the push is blocked, a third
  pull reopens it; its CALIBRATION 30970 (no endpoint reset) came back WRONG (0.303 vs 0.283) -- the reset is what
  saved 30969. No engine exception in either run.
- Owner's eye still open: the door animation's look on 30967 (and the spent zone losing its "!" -- the kit's bubble and
  the engine's own) and the toggle on 30969.
