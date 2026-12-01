# The cast battery: the headless host and the draw census, checked against the game

`headless/README.md` lists two limits this closes as far as the bench reaches:

- **One calibrated container.** The headless host's timing was calibrated against Bahamut's cast. Every other
  container was trusted because it runs the same plugin through the same host.
- **Two pages.** Channel D's draw census (`summons/draw_census.py`: which page cell each of an effect's draws
  reads, at what depth, through which CLUT) had been read off the game on two pages, one cast each.

Neither needs an edit or an eye. The s77 SFX probe logs, from inside a real cast, every primitive the plugin
emitted and every mesh Memoria built, with each textured mesh's page, depth, CLUT and u,v bound. So a stock
cast's log can be compared with the headless run and with the census directly. The in-game harness casts the
rows (`cast_battery.py`, three launches, 33 checks, 31 passed: the two that failed are the two effects below
that log no meshes); `cast_battery_score.py` reads the log.

## The result

**The census holds on every row the bench can reach.** 14 live casts of nine summon effects (ef038, ef179,
ef211, ef226, ef227, ef251, ef407, ef424, ef446): **324 of 324 census rows confirmed, none page-only, none
absent** (222 distinct rows; five effects were cast twice or more). No textured draw on the scenery surface
lacks a census row. Every texture key the game drew is one the headless run drew, with one exception that
lasts one frame. The renderer port reproduces the game's command buffer on **1,266 of 1,266** scored frames.

**The frame offset was the host's own, and it is fixed.** As first scored, each effect aligned at one
offset of its own: 0 for seven effects, +19 for four, +28 for one. The cause is the request the host handed
the plugin: it left out the flag every SFXRework cast carries, so the native program ran its own caster
channel first. With the flag (and the engine's start signal, and an enemy as the caster where an enemy
cast it) **all 21 archived casts of the twelve effects align at offset 0**, and the headless run draws
exactly the cast's first and last frame on 19 of them. *The cause of the offset*, below, has the
mechanism, the test and what it retracts.

The table, re-scored with the fixed host (`headless/sfx_host.py` `request_for`, 2026-11-28):

| effect | scored from | cast frames | headless draws | offset | frames matched | in depth too | command buffer | keys in game / shared / in-game only / headless only | census rows confirmed | page-only | absent | no census row |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ef038 Shiva | archived 08-01 | 48-391 | 48-391 | +0 | 8 of 344 | 7 | 7 of 7 | 20 / 20 / 0 / 0 | 22 of 22 | 0 | 0 | 0 |
| ef074 Goblin Punch (an enemy's) | archived 08-01 | 33-63 | 33-63 | +0 | 4 of 31 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef227 Bahamut | archived 08-01 | 11-515 | 11-515 | +0 | 67 of 501 | 59 | 59 of 59 | 39 / 39 / 0 / 0 | 37 of 37 | 0 | 0 | 0 |
| ef424 Odin short | archived 08-01 | 41-97 | 41-97 | +0 | 19 of 57 | 15 | 15 of 15 | 17 / 17 / 0 / 0 | 19 of 19 | 0 | 0 | 0 |
| ef446 Atomos short | archived 08-01 | 41-180 | 41-180 | +0 | 41 of 132 | 33 | 33 of 33 | 15 / 15 / 0 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef407 Shiva short | archived 10-23 | 49-172 | 49-201 | +0 | 119 of 120 | 118 | 118 of 118 | 9 / 9 / 0 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef074 Goblin Punch (an enemy's) | channel-D cast | 33-63 | 33-63 | +0 | 16 of 31 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef074 Goblin Punch (an enemy's) | channel-D cast | 33-63 | 33-63 | +0 | 4 of 31 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef074 Goblin Punch (an enemy's) | channel-D cast | 33-63 | 33-63 | +0 | 3 of 31 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef179 Leviathan | channel-D cast | 71-518 | 71-518 | +0 | 103 of 428 | 101 | 101 of 101 | 33 / 33 / 0 / 0 | 29 of 29 | 0 | 0 | 0 |
| ef226 Fenrir | channel-D cast | 11-473 | 11-473 | +0 | 248 of 431 | 219 | 219 of 219 | 23 / 23 / 0 / 0 | 24 of 24 | 0 | 0 | 0 |
| ef211 Phoenix | set 1 | 11-465 | 11-465 | +0 | 145 of 440 | 125 | 125 of 125 | 44 / 44 / 0 / 0 | 28 of 28 | 0 | 0 | 0 |
| ef227 Bahamut | set 1 | 11-515 | 11-515 | +0 | 64 of 485 | 57 | 57 of 57 | 39 / 39 / 0 / 0 | 37 of 37 | 0 | 0 | 0 |
| ef251 Madeen | set 1 | 69-558 | 69-558 | +0 | 111 of 484 | 104 | 104 of 104 | 45 / 44 / 1 / 1 | 39 of 39 | 0 | 0 | 0 |
| ef038 Shiva | set 2 | 48-391 | 48-391 | +0 | 335 of 342 | 329 | 329 of 329 | 20 / 20 / 0 / 0 | 22 of 22 | 0 | 0 | 0 |
| ef074 Goblin Punch (an enemy's) | set 2 | 33-63 | 33-63 | +0 | 4 of 31 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef429 Octopus | set 2 | 41-110 | 41-110 | +0 | 5 of 70 | 1 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef446 Atomos short | set 2 | 41-180 | 41-180 | +0 | 40 of 131 | 32 | 32 of 32 | 15 / 15 / 0 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef130 Magic Hammer | set 3 | 42-77 | 42-77 | +0 | 5 of 36 | 0 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef407 Shiva short | set 3 | 49-202 | 49-201 | +0 | 12 of 150 | 11 | 11 of 11 | 8 / 8 / 0 / 1 | 12 of 12 | 0 | 0 | 0 |
| ef424 Odin short | set 3 | 41-97 | 41-97 | +0 | 56 of 57 | 56 | 56 of 56 | 17 / 17 / 0 / 0 | 19 of 19 | 0 | 0 | 0 |

14 live casts (+7 pre-recorded, aligned only): census 324 of 324 rows confirmed (0 page-only, 0 absent); 0 in-game textured group(s) with no census row; 1 in-game-only key(s), 2 headless-only; command buffer 1266 of 1266 scored frames (+0 same-sequence frame(s) at other depths that differ)

offset 0 on 21 of 21 casts; headless draws exactly the cast's frames on 19; 1409 of 4363 frames match in sequence, 1267 in depth too

`py cast_battery_score.py --table <scores folders>` prints the table from the SCRATCH scores.

Read with the table:

- **"Headless draws"** is the first and last frame the headless run emits any primitive on. It equals the
  cast's own span on 19 of 21 casts. The two that differ are both Shiva's short cut: the 10-23 log stops at
  f172 (why is not recorded), and the set-3 cast has two primitives on f202 where the
  headless run stops at f201. That one frame was there before the fix too.
- **"Frames matched" is exact equality** of the whole primitive and state sequence of a frame, row for row
  (index and code). "In depth too" also requires every primitive's depth to be equal. Both are a minority
  of frames on most casts, because the real battle's camera, targets and random state are not the headless
  stage's. Where a second offset matches any frame it is a neighbouring one (a frame whose primitives do
  not change from the frame before matches at both), and it always has fewer.
- **The first effect a launch plays matches on nearly every frame**: Shiva on set 2 (335 of 342), Odin's
  short cut on set 3 (56 of 57), Shiva's short cut on 10-23 (119 of 120), and Goblin Punch on the channel-D
  log (16 of 31 against 3 or 4 on its later casts). Effects cast later in a launch match on a minority.
  That is what a random generator carried from one effect to the next would do; the reading is not tested.
  (Tested since, at the grain of rows: of nine logged casts of ef294, the one that was the first effect
  of its launch shows exactly the rows and frame counts of the fresh headless run, and the other eight
  make a read that run lacks. `RECENSUS.md` section 11a. Its primitive stream still matches on 2 of 26
  frames, like the other eight, so "nearly every frame" is not what a first cast always does.)
- **The command buffer is scored on depth-matched frames.** It was scored on sequence-matched ones. A
  mesh's place in the buffer is the place of its key's first primitive, and two particles of one code at
  other depths trade places without changing a row (`raster.input_match`, and `headless/README.md` for the
  Phoenix frame that showed it). On these 21 casts no sequence-matched frame differs either.
- **The key that differs** is Madeen's `016BFFFF`, drawn on frame 149 only, where the headless run draws
  `0162FFFF` on frame 149 only: a reserved-depth key whose page word differs (x 704 in game, x 128 headless).
  The other headless-only key is one Shiva's short cut did not draw on its set-3 cast and did on 10-23.
- **The three headless-only keys every effect had are gone.** They were the opening's caster-side burst
  over headless frames 5-44: the program's own channel, which the fixed request skips.
- **Octopus (ef429) and Magic Hammer (ef130) log no meshes.** Their own sequences load them without the camera
  (`LoadSFX` with no `UseCamera=True`), so the engine pre-records them (`SFXData.LoadSFXRawLoop`), and the probe
  writes MESH and UVR rows only from the live path's draw walk (`SFXDataMesh.Runtime.Render`). Their primitives
  are logged, so they are aligned; their keys and census rows are not judged. An enemy's Goblin Punch (ef074),
  in the logs because the bench's enemies cast it, is the same class. It is scored as an enemy's cast
  (`--caster auto` finds that: as a player's cast it sits 9 frames late).

## What is scored

For each in-game cast of an effect:

- **Alignment.** The frame offset at which the game's primitive stream equals the headless one, scanned over
  -6..+45 rather than assumed, and the number of frames that match exactly at it. At that offset, whether the
  renderer port reproduces the game's command buffer (index, key, triangle count) on the frames whose
  primitives also match in depth.
- **Keys.** The set of texture keys the game drew against the set the headless run drew. A key is a page, a
  depth and a CLUT.
- **Census.** Every census row (cell, depth, CLUT) against the game's draws: CONFIRMED when a mesh at that
  depth and CLUT has a u,v bound that touches the cell; PAGE-ONLY when such a mesh was drawn but its bound never
  reached the cell; ABSENT when the game drew no such mesh. And the other way: a textured draw on the scenery
  surface (x >= 384, y >= 256) that no census row accounts for. A 15bpp read samples no upload's bytes once the
  cast has a render target, so it is checked against the routes census instead (it named all of them).

The page and depth come from the mesh KEY, so SPRT rows (which log no tpage of their own) are attributed too.
The decode was checked against the logged tpage on every row that has one: it agreed on all of them, in every
cast above.

## The prediction, as committed before sets 2 and 3 were cast (`d0a9864e`)

Ten casts were scored first. On those ten the offset split exactly on `SFXData.FixedCameraEffects`: 0 for the
six effects on the list, +19 for the three off it. So, before casting:

| row | effect | in the list | predicted | measured |
|---|---|---|---|---|
| Stock Shiva | ef038 | yes | 0 | 0 |
| Stock Octopus | ef429 | no | +19 | **0** |
| Stock Atomos | ef446 | no | +19 | +19 |
| Stock Odin Short | ef424 | no | +19 | +19 |
| Stock Magic Hammer | ef130 | no | +19 | +19 |
| Stock Shiva Short | ef407 | no | +19 | +19 |

Five of six. **Octopus refutes the split**: it is off the list and aligns at 0.

### RETRACTED: "the list decides the load path, and the pre-recorded path leads by 19"

(The split it tried to explain was the host's own: see *The cause of the offset*. Octopus draws f41-110
under either request and asks for the caster's animation length twice at most, so it never led.)

That commit also gave a mechanism: a listed effect is played live, every other effect is pre-recorded through a
different engine callback, and the headless host transcribes only the first. It is wrong twice over, and the
battery's own output is what showed it.

- **The list is not consulted for a player's cast.** Its one reader is `BattleActionThread.LoadFromBtlSeq`,
  which transpiles an ENEMY's raw17 sequence. A player's cast takes its load path from the effect's own
  `PlayerSequence.seq`, and the three short cuts say `LoadSFX ... UseCamera=True` exactly as the full cuts do.
  They ran live: they have mesh rows, which only the live path writes.
- **The two effects that really are pre-recorded disagree with each other**: Octopus at 0, Magic Hammer at +19.

So the nine summon effects all ran on one engine path, through one callback, and the offset still takes two
values among them. The reading stays here because the next person to see "0 on the full cuts, +19 on the short
ones" will reach for the same list.

## The cause of the offset

**The headless host's request did not carry the flag an SFXRework cast carries.** Fixed in
`headless/sfx_host.py` (`REQ_SKIP_CHANNEL`, `request_for`, `signal_start`) and `headless/raster.py`;
`hx_gates.py` 9 of 9 and `rx_gates.py` 4 of 4 with it. HX7 is new and holds the fix to the game: the
frames three of these effects drew, with the two wrong requests as its falsifiers. The gates that
drive the host live were re-run against it and pass unchanged: `rx_gates.py --battery` (15 of 15 scored
owner verdicts), and tier-w's `drawn_gates` 6 of 6, `scroll_blit_gates` 8 of 8, `render_target_gates`
6 of 6 and `screen_gates` 9 of 9. Those four still read the censuses made before the fix.

What the engine does (Memoria `6b8bb2d5`):

- **`flgs` bit 0 tells the native program to skip its own caster channel**: the chant burst at the caster,
  and a wait on the caster's animation. The legacy engine sets it in three places, none of which has a
  chant: `btlseq.SeqExecVfx` (`array[3] = wSeqCode != 26 ? 0 : 1`, raw17 code 26 being "set spell
  animation" without the channel), `BTL_VFX_REQ.SetupVfxRequest` for the two system-cast summons
  (`SysPhantom`, `SysLastPhoenix`), and `btl_vfx.LoopBattleVfxForReflect` for a reflected spell.
- **SFXRework sets it on every cast.** `UnifiedBattleSequencer`'s `LoadSFX` case: `sfxArg[3] = 1`, which
  `SetupVfxRequest` copies into `flgs`. The commented-out lines beside it name the bit `SkipChannel`. The
  text sequence's own `Channel` op does the chant instead.
- **Then it sends a start signal.** `SFXDataMesh.Runtime.Load` calls `SFX.SetTaskMonsteraStart()`
  (`SFX_SendIntData(9, 0, 0, 0)`) before the first `SFX_Update` whenever bit 0 is set; the pre-recorded
  path (`SFXData.LoadSFXRawLoop`) sends it when the caster is an enemy.

The host sent `flgs = 0`, a player as the caster of everything, and no signal. So every headless program
ran its channel first.

The test, in a throwaway process, one effect per process, against every archived cast:

| request | ef424, ef446, ef407, ef130 | the seven at 0 | ef074 Goblin Punch |
|---|---|---|---|
| `flgs` 0, a player casts (the old host) | +19; draws from f5 | 0; six draw from f5, Octopus from f41 | +28 |
| `flgs` 1, a player casts | **0**; first drawn frame is the game's | 0; first drawn frame is the game's | +9 (draws f42-72) |
| `flgs` 1, an enemy casts, no start signal | | | never draws (4,000 frames) |
| `flgs` 1, an enemy casts, start signal | | | **0**; draws f33-63, the game's own span |

- **Why 19, and why not on the full cuts.** Under `flgs` 0 the short cuts and the spells asked for the
  caster's animation length 48 times and started 19 frames late; the full summon cuts asked 7 times and
  started on time, with only the burst drawn over their opening (f5-44); Octopus asked twice and drew no
  burst. Under `flgs` 1 the counts are 0, 1 and 0. A full cut's program holds its opening on its own
  clock either way: Bahamut's first drawn frame is f11 in game and f11 headless, where the old host drew
  the burst from f5.
- **Why 28.** Goblin Punch's offset was two things: 19 for the channel, and 9 for being played as a
  player's cast. An enemy's program waits on the start signal and then runs 9 frames sooner.
- **The signal is not what moves a player's cast.** With or without it the eleven player-cast effects
  score the same. The host sends it wherever bit 0 is set, as `Runtime.Load` does.
- **Target count is not it either**, and does not explain what is left: one to four targets give the
  same span and the same matched frames on ef407, ef424 and ef130.

### What the earlier trials were, read again

Four host changes were tried before the cause was known, each re-scoring an archived cast of the three
short cuts with Bahamut as the control. None moved the offset to 0, and now it is clear why: each changed
what the channel saw, none whether it ran.

1. **A longer caster animation** (codes 9 and 10 answering a real frame count, not 1). The headless run got
   LATER (offset +27 at 10 frames, +34 at 19, +37 at 30). This was the tell: the channel waits on that
   animation. The question it should have raised is why the game's program was not waiting at all.
2. **A cursor that starts shown** and follows the program's show and hide calls. The program hides it on frame
   2 and shows it on its last frame; no wait depends on it.
3. **No per-frame `SFX_UpdateCamera`.** Fewer frames matched exactly, because the camera no longer moved, and
   the best offset was the same.
4. **A background intensity the program's own sets are kept in.** The program issued more fade steps and the
   timeline did not move.

**RETRACTED: "the request flags" as ruled out.** `headless/README.md` listed them among the things an
earlier round found do not remove the opening burst. No script or record of that trial is in the
repository, so what it set cannot be checked. Bit 0 of `flgs` (offset 68 of the 72-byte request) removes
the burst on all twelve effects. That line is why this round's list of untried candidates did not have
the flags on it, and they were the answer.

Not tried, and not needed for the offset: the actor answers (positions, angles, sizes, geo flags, bone
stance: the game answers from the real battle, the host puts every actor at the origin) and the scene
answers (member flags, start type, camera index). They decide WHERE primitives land, and are the likely
reason exact frame matches stay a minority.

**What follows for a reader of headless frame numbers:** a frame number from a run made with the fixed host
is the cast's frame number, on the twelve effects measured, provided an enemy's effect is run with
`--caster enemy`. Anything written before the fix is in the old numbering. That includes the SCRATCH
censuses and the kit tables built from them: re-run under the fixed request, 254 of the 372 containers end
19 to 21 frames sooner, and 272 lose the one or two cells only the burst read (`headless/README.md`,
*What it unlocks next*). Those tables are not regenerated here.

## The offsets as first measured (a host that sent no request flag)

Kept as the record of what was measured, and so the +19 and +28 in notes, commits and SCRATCH scores of
that day can be read. Scores: the folders named under *Evidence*, without `skip-channel`.

| effect | scored from | cast frames | offset | frames matched | command buffer | keys in game / shared / in-game only | census rows confirmed | page-only | absent | no census row |
|---|---|---|---|---|---|---|---|---|---|---|
| ef038 Shiva | archived 08-01 | 48-391 | +0 | 7 of 344 | 7 of 7 | 20 / 20 / 0 | 22 of 22 | 0 | 0 | 0 |
| ef227 Bahamut | archived 08-01 | 11-515 | +0 | 32 of 501 | 32 of 32 | 39 / 39 / 0 | 37 of 37 | 0 | 0 | 0 |
| ef424 Odin short | archived 08-01 | 41-97 | +19 | 16 of 57 | 16 of 16 | 17 / 17 / 0 | 19 of 19 | 0 | 0 | 0 |
| ef446 Atomos short | archived 08-01 | 41-180 | +19 | 41 of 132 | 41 of 41 | 15 / 15 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef407 Shiva short | archived 10-23 | 49-172 | +19 | 13 of 120 | 12 of 12 | 9 / 9 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef179 Leviathan | channel-D cast | 71-518 | +0 | 103 of 428 | 103 of 103 | 33 / 33 / 0 | 29 of 29 | 0 | 0 | 0 |
| ef226 Fenrir | channel-D cast | 11-473 | +0 | 214 of 431 | 199 of 199 | 23 / 23 / 0 | 24 of 24 | 0 | 0 | 0 |
| ef227 Bahamut | set 1 | 11-515 | +0 | 29 of 485 | 29 of 29 | 39 / 39 / 0 | 37 of 37 | 0 | 0 | 0 |
| ef211 Phoenix | set 1 | 11-465 | +0 | 109 of 440 | 109 of 109 | 44 / 44 / 0 | 28 of 28 | 0 | 0 | 0 |
| ef251 Madeen | set 1 | 69-558 | +0 | 110 of 484 | 110 of 110 | 45 / 44 / 1 | 39 of 39 | 0 | 0 | 0 |
| ef038 Shiva | set 2 | 48-391 | +0 | 7 of 342 | 7 of 7 | 20 / 20 / 0 | 22 of 22 | 0 | 0 | 0 |
| ef446 Atomos short | set 2 | 41-180 | +19 | 40 of 131 | 40 of 40 | 15 / 15 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef429 Octopus | set 2 | 41-110 | +0 | 5 of 70 | pre-recorded: no mesh rows | - | - | - | - | - |
| ef424 Odin short | set 3 | 41-97 | +19 | 17 of 57 | 17 of 17 | 17 / 17 / 0 | 19 of 19 | 0 | 0 | 0 |
| ef407 Shiva short | set 3 | 49-202 | +19 | 11 of 150 | 10 of 10 | 8 / 8 / 0 | 12 of 12 | 0 | 0 | 0 |
| ef130 Magic Hammer | set 3 | 42-77 | +19 | 6 of 36 | pre-recorded: no mesh rows | - | - | - | - | - |

## What this does not show

- A CONFIRMED row says a mesh at that depth and CLUT had a bound reaching the cell. A bound is the min and max
  of u and v over a mesh's primitives on a frame: it is not a fragment, and a mesh spanning four cells touches
  all four.
- Frame counts per row differ between the game and the census (Fenrir's page: 52 frames in game, 57 in the
  census), for the reason "frames matched" is a minority. The command buffer is scored on matched frames only.
- The census's surface is the scenery page cells. The creature's parts and the framebuffer lie outside it and
  are counted apart, not judged.
- Nine of the corpus's 372 effects, all summons, all at Battle Speed 5, in scene 67, from the bench's two
  casters. The pre-recorded class (most spells) is aligned on three effects and its census rows on none.
- The census is keyed by page (a container offset); the log cannot tell two writers' bytes at one cell apart,
  so a co-transform cell is matched by cell, depth and CLUT only.

## Evidence and resting state

SCRATCH, not committed (derived from stock containers and captured frames):

- scores with the fixed host: `C:\gd\SCRATCH\summon-format\headless\cast-battery\skip-channel\`
  (`2026-08-01-u2`, `2026-10-23-ef407`, `2026-11-28-channel-d`, `set1`, `set2`, `set3`), one `efNNN.json`
  per effect; Goblin Punch is scored in three of them
- scores as first measured: `C:\gd\SCRATCH\summon-format\headless\cast-battery\` (`2026-08-01-u2`,
  `2026-10-23-ef407`, `2026-11-28-channel-d`, `2026-11-28\scores`, `scores-set2`, `scores-set3`)
- the census under the fixed request: `C:\gd\SCRATCH\summon-format\headless\census-skip-channel\`
  (the old `headless\census.json` is left as it was)
- logs: `C:\gd\SCRATCH\summon-format\repaint-w6b\capture-logs\sfxmeshprobe.cast-battery-set{1,2,3}.2026-11-28.log`
  (none hit the probe's row cap)
- frames (a sparse record, one a second): `C:\gd\SCRATCH\summon-format\headless\cast-battery\2026-11-28\set{1,2,3}`

The bench was deployed to slot 30301 for the battery and reverted after it: the install is back at field
30300's deploy (`Actions.csv` rows 192-195, no `SpecialEffects` override), checked against the same snapshot
the channel-D revert was. To cast again, deploy `rung8.field.toml` with `--id 30301` and relaunch.
