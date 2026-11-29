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
lasts one frame. The renderer port reproduces the game's command buffer on **732 of 732** scored frames.

**The frame offset is a constant of the effect, and it is not always 0.** Each effect aligns at exactly one
offset, and the same one on every repeat cast: 0 for seven effects, +19 for four, +28 for one. What decides
it is not found, and the explanation this file was first committed with is retracted below.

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

`py cast_battery_score.py --table <scores folders>` prints the table from the SCRATCH scores.

Read with the table:

- **"Frames matched" is exact equality** of the whole primitive and state sequence of a frame. It is a
  minority of frames everywhere, because the real battle's camera, targets and random state are not the
  headless stage's. It still picks the offset. Where a second offset matches any frame it is a neighbouring one
  (a frame whose primitives do not change from the frame before matches at both), and it always has fewer. The
  weakest case is Shiva's full cut: 7 frames at 0 against 4 at -2 on one cast and 3 at -1 on the other, the same
  best offset both times. On four casts no other offset matches a single frame.
- **The key that differs** is Madeen's `016BFFFF`, drawn on frame 149 only, where the headless run draws
  `0162FFFF` on frame 149 only: a reserved-depth key whose page word differs (x 704 in game, x 128 headless).
- **The three headless-only keys on every effect** are the opening's: a caster-side burst over headless
  frames 5-44 that no cast draws (`headless/README.md`, the open host finding).
- **Octopus (ef429) and Magic Hammer (ef130) log no meshes.** Their own sequences load them without the camera
  (`LoadSFX` with no `UseCamera=True`), so the engine pre-records them (`SFXData.LoadSFXRawLoop`), and the probe
  writes MESH and UVR rows only from the live path's draw walk (`SFXDataMesh.Runtime.Render`). Their primitives
  are logged, so they are aligned; their keys and census rows are not judged. An enemy's Goblin Punch (ef074),
  in the logs because the bench's enemies cast it, is the same class and aligns at +28 (4 of 31 frames, no
  other offset matching any).

## What is scored

For each in-game cast of an effect:

- **Alignment.** The frame offset at which the game's primitive stream equals the headless one, scanned over
  -6..+45 rather than assumed, and the number of frames that match exactly at it. At that offset, whether the
  renderer port reproduces the game's command buffer on those frames (index, key, triangle count).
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

## The cause of the offset is NOT found

What is measured: the offset is fixed per effect (same on every repeat, and Bahamut's holds across two
casters), and its values so far are 0 (Shiva, Bahamut, Leviathan, Fenrir, Phoenix, Madeen, Octopus), +19 (the
three short cuts, Magic Hammer) and +28 (Goblin Punch). The game is the one ahead: an event on game frame f is
on headless frame f + offset.

Four host changes were tried in a throwaway process, each re-scoring an archived cast of the three short cuts
with Bahamut as the control. They were chosen under the retracted reading, as differences between the two
engine callbacks; what they show stands on its own. **None moved the offset.**

1. **A longer caster animation** (codes 9 and 10 answering a real frame count, not 1). The headless run gets
   LATER (offset +27 at 10 frames, +34 at 19, +37 at 30), the wrong direction. And both engine callbacks answer
   1 as shipped (`BattleCallbackReaderTrackBtlMovement` is `false`).
2. **A cursor that starts shown** and follows the program's show and hide calls. The program hides it on frame
   2 and shows it on its last frame; no wait depends on it.
3. **No per-frame `SFX_UpdateCamera`.** Fewer frames match exactly, because the camera no longer moves, and the
   best offset is the same.
4. **A background intensity the program's own sets are kept in.** The program issues more fade steps and the
   timeline does not move.

Not tried: the actor answers (positions, angles, sizes, geo flags, bone stance: the game answers from the real
battle, the host puts every actor at the origin), the party and scene answers (member flags, start type,
target count, camera index), and whatever the sequence does between `LoadSFX` and `PlaySFX`.

**What follows for a reader of headless frame numbers:** a headless frame is a cast frame only after the
effect's offset has been measured against a capture. Twelve are measured here.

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

- scores: `C:\gd\SCRATCH\summon-format\headless\cast-battery\` (`2026-08-01-u2`, `2026-10-23-ef407`,
  `2026-11-28-channel-d`, `2026-11-28\scores`, `scores-set2`, `scores-set3`), one `efNNN.json` per effect
- logs: `C:\gd\SCRATCH\summon-format\repaint-w6b\capture-logs\sfxmeshprobe.cast-battery-set{1,2,3}.2026-11-28.log`
  (none hit the probe's row cap)
- frames (a sparse record, one a second): `C:\gd\SCRATCH\summon-format\headless\cast-battery\2026-11-28\set{1,2,3}`

The bench was deployed to slot 30301 for the battery and reverted after it: the install is back at field
30300's deploy (`Actions.csv` rows 192-195, no `SpecialEffects` override), checked against the same snapshot
the channel-D revert was. To cast again, deploy `rung8.field.toml` with `--id 30301` and relaunch.
