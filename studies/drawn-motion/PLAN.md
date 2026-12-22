# Drawn motion: a painted flag that moves, and a painted door that opens

**Status: rung 1 built, not yet seen in the game.** The kit has `[[tile_animation]]`
([FORMAT](../../ff9mapkit/docs/FORMAT.md#tile_animation-optional-repeatable-a-painted-patch-that-moves)): a loop of
painted pictures, started with the ops and the rate the engine source shows for two of the game's own loops (fields 2925
and 66). That is all the evidence there is until the census is run. No room uses the block. Two tools are here: a mock-up of the first
flag made from the committed art, which also writes the pictures and the row a room would ship
([`preview_pennant.py`](preview_pennant.py)), and a census of the stock game that has **not been run on real data yet**,
because it needs a PC with the game on it ([`census.py`](census.py), self-test passes).

**The rule for this arc (owner): faithful first, enhancements after.** So the kit does what stock does and no more, until
the census or the owner says otherwise. What is held back is listed under *Held back*.

For Highgale Heights ([`../aerie-campaign/`](../aerie-campaign/README.md)). **First piece: the red pennant on the Signal
Tower.** The door comes second, at the Spur Gate.

![the same eight pictures at three speeds](preview/pennant_speeds.gif)

## How the stock game does it

It is a flip-book. The background is a stack of small pictures ("overlays"). A **tile animation** is a list of overlays;
each tick the engine shows one of them and hides the others. Nothing bends or slides: every pose of a flag or a door is
its own painted patch, the size of the thing that moves.

| Op | What it does |
|---|---|
| `RunTileAnimation(a, start)` 0x5F | arms animation `a` at a picture. **Alone it never steps**: it needs the Loop flag |
| `SetTileAnimationFlags(a, 16)` 0x64 | 16 = loop, 32 = back and forth, 48 = loop back and forth |
| `SetTileAnimationSpeed(a, rate)` 0x61 | 256 = a new picture every tick (30 a second), 128 = 15 a second, negative = backwards |
| `RunTileAnimationEx(a, from, to)` 0x65 | plays once and **stays on the last picture** |
| `SetTileAnimationPause(a, pic, ticks)` 0x63 | holds one picture longer |
| `SetTileAnimationFrame(a, pic)` 0xE7 | shows one picture and stops; 255 hides them all |

**Things that never stop** (engine source): 0x5F + loop flag 16 + speed **128**. That is what Memoria itself writes
when it restores a missing one in Crystal World (field 2925), and field 66's animations 2 and 3 run at 128 as well.

**Doors and switches** ([`../mechanism/PLAN.md`](../mechanism/PLAN.md)): 0x65 over five pictures, once.
704's bell door runs at 256, so it opens in a sixth of a second; 302's ice melts at 96; 1418's switch uses +80 and −80
and shuts by playing backwards.

**What stock also has, and why it is not this:** `MoveTileLoop` 0x5C slides an endless strip (water, sky). It moves the
stock tile sprites one by one, and a kit PNG layer has none, so it does nothing on our rooms.

**Not known yet:** how many pictures a stock *flag* has, its size and its rate. No public source has those numbers;
`census.py --all` reads them from an install.

## The rules our version has to follow

Read from Memoria v2026.11.09, the base our engine is built on. The local patches do not touch any of this.

1. **The script must start it.** `FieldMap.BG_init` resets every animation after the `.bgx` loads, so `Loop:` and
   `FrameRate:` written in the `.bgx` are thrown away.
2. **Start it again after a battle.** The field reloads, so the same ops go in Main_Init and the after-battle handler.
3. **256 overlays a room, hard.** Overlay numbers are one byte: number 257 silently replaces overlay 0, the whole
   picture. The kit now refuses it in every room that ships its own art (it only looked when there was a `[[gauge]]`).
4. **Every picture loads visible**, and the engine hides all but one the first time it steps the animation. Main_Init
   starts it while the screen is still black, so stock's three ops are enough and the kit sends nothing else.
5. **The rate sets how evenly it runs.** From the engine's arithmetic, for 8 pictures: 128 gives 2 ticks each, 86 gives
   exactly 3, 64 gives 4. 96 runs 3, 3, 2, which stutters.
6. **Cloth loops one way.** Back and forth holds the end pictures longer (3 and 4 ticks where the others get 2) and
   makes the wave run back into the pole. It suits a hanging sign or a bell.
7. **A finishing door costs others a tick.** When a play-once animation ends, the engine skips every higher-numbered
   animation that tick. Give doors the highest numbers.
8. **One clear game pixel round every picture** (the texture wraps), and all pictures of one flag share a box.
9. **New art needs a new file name** to show on a reload: overlay textures are cached by path.

## What the Highgale art needs

**The flag is still in the big picture.** Every flag in these rooms is painted into `plate.png`, including the ones that
were also cut out as front pieces. Put a moving flag on top and the old one shows behind it. Two ways out:
- **Patch it**, where only Mist is behind. Tested here on the pennant: the Mist from just above, blended at its edges,
  leaves no visible seam (`preview_pennant.py`, `clean`). No Blender needed.
- **Render the room again without the flag**, where there is timber, rock or a pole behind. The tower already did this
  for its mirror (`art.py render --room tower --tag nomirror -- --mirror 0`).

**Advancing the cloth's phase is not enough.** `artpass/tower.py flag()` ripples the cloth *sideways*. From this camera a
whole cycle moves it 0.6 px up and down and 4.4 px along its length: the tip slides in and out and no wave is seen. The
projection agrees with the painting (pole at x 135, tip 102-107). Adding an equal *vertical* ripple gives about 5 px, and
that reads as cloth. The phase has to **fall** (`sin(6.5 s − phase)`), or the wave runs from the tip to the pole.

**Wind** (`brief/STYLE.md`): it blows from WSW, so flags stream right; the tower looks east, so there they stream left.
Indoors, cloth hangs still.

| Piece | Behind it | Depth slices | Overlays now | Order |
|---|---|---|---|---|
| **Signal Tower, red pennant** | Mist only; nobody walks near | 1 | 26 | **1** |
| Signal Tower, code flags | Mist, some timber | 1 | 26 | 2 |
| Yard, two swallowtails | one Mist, one timber | 1 | 7 | 2 |
| Spur Gate, pennant | straw dummies and the road: needs a render without it | 1 | 53 | 3 |
| Shrine, blue rag | the shrine; a walker can pass behind the rag | 5 | 23 | 3 |
| Flag Stair and Cloister lines | rock and steps; their painted shadows would stay still | 7 to 43 a line | 176, 158 | last, or only a few flags |
| **Door:** Spur Gate leaves (`front_leaves`) | painted standing open today; the shut and half-shut poses are new renders | 15 | 53 | 4 |

The tower wins on every count: one fixed screen, always in view, no depth, no shadow, room to spare. The pennant is
about 100 px wide on a 1280 px screen.

The gate at 15 slices × 5 pictures ends at 113 overlays, well inside the limit. The Flag Stair's biggest line (43
slices × 8 pictures) does not fit at all.

## The recipe for the pennant

- **8 pictures**, one whole wave, so the last runs into the first.
- One shared box of 38 × 15 game px at (99, 232), `z` just in front of the plate (3990; the plate is 4000).
- The cloth runs one game pixel over the pole. Without that a pale line shows between them (it did in the first mock-up).
- **Rate 128, stock's own** (15 pictures a second).
- Where a room has several flags, start each on a different picture so they do not beat together.

Tried on a scratch copy of the tower, outside the repo: it builds with no new warning, 34 of 256 overlays, 13 more bytes
of script, and played through the engine's rules it shows one pennant a tick, two ticks each, with the rest of the room
unchanged. (The room's exits were left out of that copy: their template comes from an install.)

## Held back

Not stock as far as we know, so not in the kit. Each waits for the census to show stock doing it, or for the owner.

- **A slower calm and a gust.** Rate 86 when calm (10 a second) and 128 for a gust, the same pictures. "The first gust"
  in `story.toml` asks for the flags to speed up; that is one op up and one op back. `rate = 86` can be written today;
  changing it during play cannot.
- **Back and forth** (flag 32) and **holding one picture longer** (0x63). Both ops exist; no stock use is on record here.
- **Starting only when a story flag says so.** Stock gates some of its tile animations (field 64, on the scenario
  counter), so this one is likely to be faithful once the census is read.

## The way there

| Rung | What | Where |
|---|---|---|
| 0 | **Stock census.** Correct the picture count, patch size and rates above against real flags and doors | the PC with the game |
| 1 | **Kit block ★ BUILT**: `[[tile_animation]]`, a loop only. Doors play once and belong to `[[mechanism]]` (rung 4). Owed on the PC: one test that needs the game's templates, and `py -m ff9mapkit._regen_fieldschema --check` | done in the cloud |
| 2 | **Bench:** the tower's pennant in a scratch copy of the room (a `30xxx` id), not in 31713. Check: it loops, survives a battle and a reload, no flash on entry | the PC (the pictures and the row are ready: `preview_pennant.py`) |
| 3 | **Into the real tower**, then the code flags and the Yard's two, then the Gate pennant and the Shrine rag | patches in the cloud, renders and builds on the PC |
| 4 | **The gate.** `[[mechanism]] anim` works only on forked stock rooms today; open it to our own. Five poses of the leaves from Blender, one animation for each depth slice, the walkmesh shut and opened with them | mostly the PC |

Rung 0 can still change a default (the rate, how many pictures a flag wants), not the block.

Known gap: the Workspace's Place tab draws `[[layers]]` only, so a moving flag is not in its picture of the room.

## What needs the PC

| Needs it | Does not |
|---|---|
| the stock census (reads the game's own files) | the kit block and its tests |
| Blender renders: a clean plate over timber, the gate's poses | the pennant's pictures and its patch |
| building any room (its script starts from the game's own template), deploying, looking at it in the game | mock-ups like the one above |

On the PC, one command (it only reads the game; Ctrl+C keeps what was read so far):

```
py studies/drawn-motion/census.py --all
```

It writes `census.tsv` (numbers and names, fine to commit) and `out/index.html`, a page of every loop and door moving in
its place: click the flags and doors there and copy the two lines it makes. The page is the game's art, so `out/` is
ignored by git and stays on the PC. At the end it prints how many of the game's loops start the way `[[tile_animation]]`
starts its own: the same three ops, in the same order, at rate 128.

In the table, look for `loop` rows with a small patch up in the sky (flags) and `once` rows on exits (doors). An owner who
knows which stock rooms have a waving flag will find them faster by naming the ids.

## Checked, and not checked

- Checked: the engine rules (read in the source; the timing in rules 5 and 6 replayed step by step), the ripple numbers
  (projected through the room's own camera), the patch and the eight pictures (looked at), the census's reading of a
  scene and a compiled script built with known answers. The kit block: `ff9mapkit/tests/test_tile_animation.py` builds a
  room and plays its files through a transcription of the engine's rules, on a stand-in script with no game data.
- Not checked: anything in the game. The mock-up is a GIF at 30 ticks a second, not a playtest, and its colours are
  slightly reduced by the format. The census has never read a real field.

## On the PC: the census, start to finish

For a Claude session on the owner's PC. The owner should have nothing to do but start it.

1. **Get this branch in a worktree of its own**: fetch `claude/stoic-sagan-3th73v`, then `git worktree add --detach`. Leave
   the main checkout as it is; other sessions share it.
2. **Run it**: `census.py --self-test`, then `census.py --all` in the background. It has only ever run on a made-up
   install, so if a real field breaks it, fix the script and run again.
3. **Sort the pictures yourself.** Make labelled contact sheets from `out/*.gif` (a few frames of each), save them in
   `out/`, and look at every loop and every play-once animation. List the flags and cloth, and the doors. Ask the owner
   only about ones that really are unclear, a few at most.
4. **Write down what stock does**, in *How the stock game does it* above: for its flags, how many pictures, how long each
   is held, the rate, the patch size, the depth; for all its loops, how many start with the kit's three ops in the
   kit's order, and how many at rate 128. Do the same for the doors.
5. **Correct whatever stock contradicts**: the defaults in `ff9mapkit/ff9mapkit/content/tile_animation.py` (with its tests
   and docs), the pennant's recipe above, and *Held back*. Faithful first: no enhancements.
6. **Pay the two debts** from the cloud: `py -m ff9mapkit._regen_fieldschema --check` from `ff9mapkit/`, and
   `tests/test_tile_animation.py` where the templates are, so its last test really runs.
7. **Commit `census.tsv` and the text, never anything in `out/`** (the game's art; this repo is public), and push with
   `git push origin HEAD:claude/stoic-sagan-3th73v`. No pull request.

Not part of this: making or changing any room, deploying anything, touching an engine file. Finish by telling the owner,
in a few lines, what a stock flag is and what changed because of it, and ask whether to try the pennant in a scratch copy
of the Signal Tower.
