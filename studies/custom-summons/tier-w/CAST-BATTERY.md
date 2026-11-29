# The cast battery: the headless host and the draw census, checked against the game

`headless/README.md` lists two limits this closes as far as the bench reaches:

- **One calibrated container.** The headless host's timing was calibrated against Bahamut's cast. Every other
  container was trusted because it runs the same plugin through the same host.
- **Two pages.** Channel D's draw census (`summons/draw_census.py`: which page cell each of an effect's draws
  reads, at what depth, through which CLUT) had been read off the game on two pages, one cast each.

Neither needs an edit or an eye. The s77 SFX probe logs, from inside a real cast, every primitive the plugin
emitted and every mesh Memoria built, with each textured mesh's page, depth, CLUT and u,v bound. So a stock
cast's log can be compared with the headless run and with the census directly. The in-game harness casts the
rows (`cast_battery.py`); `cast_battery_score.py` reads the log.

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
  cast has a render target, so it is checked against the routes census instead.

The page and depth come from the mesh KEY, so SPRT rows (which log no tpage of their own) are attributed too.
The decode was checked against the logged tpage on every row that has one: it agreed on all of them, in every
cast below.

## The prediction, written before sets 2 and 3 were cast

Ten casts were scored first: today's two channel-D casts, three archived logs, and battery set 1. On those ten
the frame offset took two values, and it split exactly on the engine's own list:

- **offset 0**: Shiva full (ef038), Bahamut (ef227, twice, two casters), Leviathan (ef179), Fenrir (ef226),
  Phoenix (ef211), Madeen (ef251). All six are in `SFXData.FixedCameraEffects`.
- **offset +19** (the game runs 19 frames ahead of headless): Odin short (ef424), Atomos short (ef446), Shiva
  short (ef407). None is in the list.

The list is not cosmetic. `SFXData`'s load loop takes one of two paths on it: a listed effect is played LIVE
(`SFXDataMesh.Runtime`, callback `BattleCallbackDummy`), every other effect is PRE-RECORDED before it plays
(`LoadSFXRawInit` / `LoadSFXRawLoop`, callback `BattleCallbackReader`). The headless host transcribes the first.

So, before casting them:

| row | effect | in the list | predicted offset |
|---|---|---|---|
| Stock Shiva | ef038 | yes | 0 |
| Stock Octopus | ef429 | no | +19 |
| Stock Atomos | ef446 | no | +19 |
| Stock Odin Short | ef424 | no | +19 |
| Stock Magic Hammer | ef130 | no | +19 |
| Stock Shiva Short | ef407 | no | +19 |

ef429 and ef130 have never been aligned against a capture. A listed effect at +19, or an unlisted one at 0,
refutes the split.

## Results

(Sets 2 and 3 pending.)

## The cause of the 19 frames is NOT found. Four mechanisms are ruled out

Each was tested by changing the headless host in a throwaway process and re-scoring an archived cast of the
three +19 effects, with Bahamut as the control. None moved the offset.

1. **The caster's animation length.** `BattleCallbackReader` can answer the animation queries (codes 9 and 10)
   from the real animation. It does so only under `BattleCallbackReaderTrackBtlMovement`, which is `false` in
   the engine: it answers a literal 1, as the live callback does. And reporting a longer animation headless
   makes the headless run LATER (offset +27 at 10 frames, +34 at 19, +37 at 30), the wrong direction.
2. **The cursor.** The pre-record callback starts with the target cursor shown and tracks the program's
   show/hide calls; the host answers "not shown". Modelled: the program hides it on frame 2 and shows it on its
   last frame, and no wait depends on it. Offset unchanged.
3. **The per-frame camera update.** The pre-record loop never calls `SFX_UpdateCamera` (the call is commented
   out); the live path and the headless loop call it every frame. Suppressed headless: fewer frames match
   exactly, because the camera no longer moves, and the best offset is still +19.
4. **The background fade.** The pre-record callback keeps the intensity the program sets and hands it back;
   the live one swallows the set. Modelled: the program issues more fade steps and the timeline does not move.

What is left that differs between the two callbacks is the actor queries (positions, angles, sizes, geo flags,
bone stance: the pre-record path answers from the real battle, the host puts every actor at the origin) and
the party and scene answers (member flags, start type, target count, camera index). Not tested.

**What follows for a reader of headless frame numbers:** on a `FixedCameraEffects` member a headless frame is a
cast frame; on any other effect it is 19 frames later than the cast's, on every cast measured so far.

## What this does not show

- A CONFIRMED row says a mesh at that depth and CLUT had a bound reaching the cell. A bound is the min and max
  of u and v over a mesh's primitives on a frame: it is not a fragment, and a mesh spanning four cells touches
  all four.
- The real battle's camera, targets and random state are not the headless stage's. Frame counts per row differ
  (Fenrir's page: 52 frames in game, 57 in the census), and only a minority of frames carry the identical
  primitive stream. The command buffer is scored on those frames only.
- The census's surface is the scenery page cells. The creature's parts and the framebuffer lie outside it and
  are counted apart, not judged.
- Every cast ran at Battle Speed 5, in scene 67, from the bench's two casters.
- The census is keyed by page (a container offset); the log cannot tell two writers' bytes at one cell apart,
  so a co-transform cell is matched by cell, depth and CLUT only.

## Evidence

SCRATCH, not committed (derived from stock containers and captured frames):

- scores: `C:\gd\SCRATCH\summon-format\headless\cast-battery\` (`2026-08-01-u2`, `2026-10-23-ef407`,
  `2026-11-28-channel-d`, `2026-11-28\scores`), one `efNNN.json` per scored effect
- logs: `C:\gd\SCRATCH\summon-format\repaint-w6b\capture-logs\sfxmeshprobe.cast-battery-set*.2026-11-28.log`
- frames (a sparse record, one a second): `C:\gd\SCRATCH\summon-format\headless\cast-battery\2026-11-28\set*`
