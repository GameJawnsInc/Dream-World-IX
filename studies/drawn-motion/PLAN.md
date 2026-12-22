# Drawn motion: a painted flag that moves, and a painted door that opens

**Status: rung 3 is done: fifteen flags move in four real rooms, deployed and looked at in the game: the Signal Tower's pennant and
ten code flags (31713), the Drill Yard's two pennants (31711), the Spur Gate's pennant (31710), the Offering Shrine's blue rag (31706).** The kit has
`[[tile_animation]]` ([FORMAT](../../ff9mapkit/docs/FORMAT.md#tile_animation-optional-repeatable-a-painted-patch-that-moves)):
a loop of painted pictures. The census ([`census.py`](census.py), its numbers in [`census.tsv`](census.tsv)) read every
stock room, and the block starts a loop the way the game does. Rung 4 is done too: the
Spur Gate's doors (31710) are shut until the first scene there is over, and swing open at its end.
[`preview_pennant.py`](preview_pennant.py) is a mock-up of the first flag made from the committed art; it also writes the
pictures and the row a room would ship.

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
| `ActivateTileAnimation(a, 1)` 0x60 | turns `a` on at the picture it is on; before the 16, the same loop as 0x5F from picture 0 |
| `SetTileAnimationFlags(a, 16)` 0x64 | 16 = loop. 32 = back and forth, but **the game only ever sends 16** |
| `SetTileAnimationSpeed(a, rate)` 0x61 | 256 = a new picture every tick (30 a second), 128 = 15 a second, negative = backwards |
| `RunTileAnimationEx(a, from, to)` 0x65 | plays once and **stays on the last picture** |
| `SetTileAnimationPause(a, pic, ticks)` 0x63 | holds one picture longer. Two uses in the whole game, on machinery (fields 56 and 57) |
| `SetTileAnimationFrame(a, pic)` 0xE7 | shows one picture and stops; 255 hides them all |

### A stock flag

**4 to 8 pictures, each held one step, played one way for ever at a rate of 64 to 144.** One whole wave takes 8 to 16
ticks, a quarter to half a second. It is opaque, cut to the cloth's shape, and the sky or wall behind it is painted whole
(all of it in seven of these ten; in 800, 807 and 159 only part, as far as whole tiles show). Sizes are the cloth's own,
in game px, measured from the pixels that change; smaller depth is nearer the camera.

| Where | Pictures | Rate | Cloth | Depth |
|---|---|---|---|---|
| 456 #1, Dali's observatory, a red windsock on the sky | **14** | 64 | 55 x 56 | 626-4029 |
| 800 #1, South Gate | 5 | 128 | 38 x 25 | 4000 |
| 801 #0, South Gate | 6 | 144 | 34 x 22 | 2973 |
| 807 #2, South Gate, a torn pennant | 4 | 128 | 22 x 42 | 8 |
| 851 #3, North Gate, two far groups | 8 | 128 | 44 x 11, 30 x 9 | 3477 |
| 852 #0, North Gate, two red flags | 8 | 144 | 41 x 25, 19 x 16 | 8 |
| 574 #1, Lindblum, a red pennant | 7 | 128 | 15 x 9 | 4004 |
| 574 #2, Lindblum, a pennant | 7 | 112 | 10 x 8 | 4004 |
| 159 #0, Alexandria castle, two flags (also 1220, 1812, 1815, 1816) | 5 | 96 | 24 x 34, 26 x 33 | 1388-1450 |
| 102 #1, Alexandria's spires, four flags (also 1852, 2052) | 5 | **changes, 32-133** | 10 x 32 to 20 x 48 | 1596-1897 |

- **The windsock is the slow one:** 56 ticks a turn, near two seconds.
- **Several flags in one room** share one animation (102, 159, 851, 852) or have one each at different rates (574). They
  are not started on different pictures.
- **The gust is stock.** In Alexandria a small script of its own changes the flags' speed for ever: 96 for 2 ticks, 53 for
  50, 73 for 90, 133 for 120, 32 for 80, 121 for 90, 53 for 50, 96 for 60, then again, about 18 seconds a turn. The hung
  cloths of 103 and the boats of 106 do the same with numbers of their own. No other flag changes speed.
- **Hung cloth, banners and awnings** are the same thing, a little slower: 5 to 9 pictures at 40 to 128 (103, 161, 567,
  568, 569, 575, 576, 1314, 1315 and their later visits; Alexandria's change speed). One line of washing (555 #1) is
  shown picture by picture by its script instead, with 0x65.

### Every loop in the game

482 in 276 rooms (a later visit to a room counts again): water, smoke, wheels, lamps, cloth.

| | of 482 |
|---|---|
| started by exactly the kit's three ops, in the kit's order (0x5F, 0x64, 0x61) | 239 |
| the same, or with 0x60 for 0x5F, which does the same | 347 |
| begun on picture 0 | 376 |
| started in Main_Init | 443 |
| every picture held one step | 478 |
| back and forth, or a picture used twice | 0 |
| at rate 128 and no other | 149 |
| more than one rate | 79 |
| a start the script can skip (it asks something first) | 92 |

**There is no one stock rate.** 128 is the commonest; 64, 96, 112, 80, 48 and 144 follow. 28 loops run backwards at some
point and 22 faster than 256, so that they skip pictures; no flag does either. Of the 135 loops that start another way,
134 still send a start, the 16 and a rate, in another order or with more rate changes after them. In 95 of the 107 rooms with more than one loop, all of them begin on the same picture.

### Doors

159 animations in 95 rooms: doors, gates and hatches. **Five pictures** (88 of them; 4 in another 28; 2 to 20 in all),
0x65 then 0x61, once, at **256** (105) or 128 (42). So a stock door opens in a sixth of a second, or a third. The patch is
about 48 x 80 px (the middle one), opaque, at the doorway's own depth. 41 are also played backwards to shut, by a negative
rate or by naming the last picture first. 144 are behind a question in the script.

**Other things played once** ([`../mechanism/PLAN.md`](../mechanism/PLAN.md)): 302's ice melts at 96; 1418's switch uses
+80 and −80 and goes back by playing backwards; 66's stage trapdoors are 15 pictures at 128.

**What stock also has, and why it is not this:** `MoveTileLoop` 0x5C slides an endless strip (water, sky). It moves the
stock tile sprites one by one, and a kit PNG layer has none, so it does nothing on our rooms.

**How the flags and doors were picked out:** Claude looked at a strip of every loop and every play-once animation. The owner has not checked the picks. The doors are every `once` row of these rooms, or only the
numbered ones: 50-55, 58, 101, 103 #2 #3, 150, 153, 200, 202-205, 207, 350, 351, 353, 356, 359, 403, 455, 505, 552, 554,
555 #2, 556, 570 #2, 574 #0, 575 #0, 601, 619, 660, 702-704, 707, 752, 753, 762, 763, 800 #0, 900, 902, 904-907, 912, 914,
915, 1055, 1105, 1151, 1203, 1204, 1207, 1212, 1302, 1305, 1422, 1450, 1451, 1458, 1460, 1602, 1607, 1702, 1706, 1818,
1820, 1821, 1823, 1851, 1853, 2001, 2007, 2102, 2105, 2152, 2251, 2305, 2364, 2406, 2705-2708, 2803, 2853, 2906, 2916, 2918.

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
   exactly 3, 64 gives 4. 96 runs 3, 3, 2. Stock does not mind: its castle flags run at 96, its gate flags at 144.
6. **Cloth loops one way.** Back and forth holds the end pictures longer (3 and 4 ticks where the others get 2) and
   makes the wave run back into the pole. No stock loop does it.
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
| Shrine, blue rag | the paved floor; a walker can pass behind the rag | 1 (planned as 5) | 23 | 3 |
| Flag Stair and Cloister lines | rock and steps; their painted shadows would stay still | 7 to 43 a line | 176, 158 | last, or only a few flags |
| **Door:** Spur Gate leaves (`front_leaves`) | painted standing open today; the shut and half-shut poses are new renders | 1 (planned as 15) | 61 | 4 |

The tower wins on every count: one fixed screen, always in view, no depth, no shadow, room to spare. The pennant is
about 100 px wide on a 1280 px screen.

The gate at 15 slices × 5 pictures ends at 113 overlays, well inside the limit. The Flag Stair's biggest line (43
slices × 8 pictures) does not fit at all.

## The recipe for the pennant

- **8 pictures**, one whole wave, so the last runs into the first.
- One shared box of 38 × 15 game px at (99, 232), `z` just in front of the plate (3990; the plate is 4000).
- The cloth runs one game pixel over the pole. Without that a pale line shows between them (it did in the first mock-up).
- **Rate 128** (15 pictures a second): 16 ticks a wave. That is exactly 851's far flags, eight pictures at 128, and the
  size is that of 800's and 801's cloth. Nothing in the recipe had to change.
- Where a room has several flags, do as stock does: one patch with all of them, or a row each at different rates.

Tried on a scratch copy of the tower, outside the repo: it builds with no new warning, 34 of 256 overlays, 13 more bytes
of script, and played through the engine's rules it shows one pennant a tick, two ticks each, with the rest of the room
unchanged. (The room's exits were left out of that copy: their template comes from an install.)

## Held back

**Stock does these, and the kit does not yet.** They are faithful, but they are new features, so they wait for the owner.

- **A gust.** One rate per flag is what most stock flags have, and what the kit has. Alexandria's changes its rate on a
  timetable (above). "The first gust" in `story.toml` asks for the flags to speed up, which is one op up and one op back.
- **Starting only when the story says so.** 92 of the 482 loops can be skipped by their script.
- **Backwards, or faster than 256.** `rate` takes 1 to 256. For backwards, list the pictures the other way round.

**Stock does not do these, so they stay out:** back and forth (never), and holding one picture longer (two machines).

## The way there

| Rung | What | Where |
|---|---|---|
| 0 | **Stock census ★ DONE**: every room read, the flags and doors above | the PC with the game |
| 1 | **Kit block ★ BUILT**: `[[tile_animation]]`, a loop only. Doors play once and belong to `[[mechanism]]` (rung 4). Its tests and the schema check pass on the PC, with the game's own template | done |
| 2 | **Bench ★ DONE**: the tower's pennant in a scratch copy of the room (30989), not in 31713. It loops, it is there again after a reload and after a battle, and nothing flashes on entry ([below](#rung-2-the-pennant-in-the-game)) | done |
| 3 | **★ DONE**: the real tower, its code flags, the Yard's two, the Gate's pennant and the Shrine's rag ([below](#rung-3-the-real-tower)) | patches in the cloud, renders and builds on the PC |
| 4 | **The gate ★ DONE**: the kit plays a painted door in our own rooms, a scene can open it, and the real Spur Gate opens at the end of its scene S11 ([below](#rung-4-the-gate)) | done |

### Rung 2: the pennant in the game

[`bench/pennant_bench.py`](bench/pennant_bench.py) writes the scratch copy and then plays it through the test harness,
with the game slowed to a fifth so that each picture is caught several times. [`bench/read_frames.py`](bench/read_frames.py)
says which picture is up in each frame, or none, or all eight at once. The copy differs from the tower in three things:
the plate without its painted pennant, the pennant's row, and an `[encounter]` with rate 0, which brings the after-battle
handler. The real tower has no fights, so it has no handler and needs none.

| Looked at | What the frames show |
|---|---|
| a long look, 96 frames | all eight pictures, in order, one at a time; none left out |
| entry, from the warp until the room is up | black, then one pennant from the first frame that shows anything, already moving. Never none, never all eight |
| the room loaded again, 72 frames | the same loop |
| after a fight (scene 67), from black until the room is up, then 72 frames more | the same: one pennant from the first frame, then the same loop |
| speed, over every look | 14.8 to 15.4 pictures a second; rate 128 is 15. A wave is a little over half a second |

**Beside stock's own flag** ([`bench/stock_flags.py`](bench/stock_flags.py)): the red flags of 851, the North Gate, looked at
the same way in the game, come round after exactly 8 pictures at 14.98 a second. Ours and stock's keep the same time.

**The owner looked at it in the game: "Looks right."** Nothing in the recipe changes.

### Rung 3: the real tower

The tower was repainted (the scale pass) after rung 2, so the pictures were cut again from the new painting. That is now one
command, [`../aerie-campaign/artpass/tower_pennant.py`](../aerie-campaign/artpass/tower_pennant.py): it takes the painted
pennant out of both of the room's plates and cuts the eight pictures. **Run it after every new finish of the tower**, or a
second, still pennant shows behind the moving one. It stops when the pennant is not where it expects it.

- Cutting it again fixed two small flaws of the scratch copy: the patch had shaved the left side off the pole and its knob,
  and a pale fleck in the paint was carried along the cloth.
- The code flags now hang from an arm just under the pennant. The wave stays about two game pixels above it.
- Against the room as it was installed, only the pennant differs: 13 bytes of script, the scene list, the plate's patch and
  the eight pictures.
- In the game (`bench/pennant_bench.py`): one pennant from the first frame that shows anything, all eight pictures in
  order, none left out, the same after loading the room again, 15.0 to 15.3 pictures a second. The room has no fights, so
  rung 2's copy is what shows that the loop comes back after one.

**The code flags and the Yard's pennants** are cut by one tool,
[`../aerie-campaign/artpass/flags.py`](../aerie-campaign/artpass/flags.py), also to be run after every new finish.

- **As stock does it:** a group of flags is one patch (the deck's three, the mast's seven, the Yard's two), rate 128, eight
  pictures. The flags of a group are painted at different moments of the wave, so they do not swing as one.
- **The code flags are small,** about 10 x 10 game pixels; stock's smallest is 10 x 8. They swing about one game pixel, with
  half a wave along them.
- **Behind the tower's flags** is only Mist: it is drawn across from beside them, row by row, so the swells run on. **Behind the
  Yard's left pennant** is the timber tower: the Yard was rendered and painted once more without the cloth
  (`yard.py --flags 0`) and patched from that.
- **A long pennant and a square flag need different masks.** Closing the holes in a square flag's mask mends its seams; on a
  swallowtail it fills the notch and cuts the tails.
- In the game, both rooms: every group shows one picture at a time, all eight, in step with the other groups, single from the
  first frame that shows anything, the same after loading the room again. 14.7 to 15.1 pictures a second; the slowest was the
  Yard on a busy PC, where the whole game ran late. Without pictures being taken both rooms run at 60 frames a second.
- Overlays: the tower 50, the Yard 18, of 256.

**The Gate's pennant and the Shrine's rag** are cut by the same tool, each from its room rendered and painted once more without
the cloth (`gate.py --flags 0`, `shrine.py --flags 0`).

- **Both rooms are cut in depth slices,** and the painted cloth lay in several of them: it is taken out of every slice as well as
  out of the plate. The Gate's straw dummies and the Shrine's paving are whole behind the moving cloth.
- **The rag's knot stays on the stick as painted;** only the free ends move.
- **One layer is enough for the rag.** Painted, it ran through four slices. Of 1,804 places a person can stand, the body crosses
  the cloth in front of it from seven, by a hair's breadth; from everywhere else it is behind. Nobody can get onto the Gate
  pennant's part of the screen at all.
- In the game, both rooms: single from the first frame that shows anything, all eight pictures in order, none left out, the same
  after loading the room again, 15.0 to 15.2 a second. In the Shrine the rag draws over Freya where she stands behind it, in
  every picture of the loop ([`bench/behind_rag.py`](bench/behind_rag.py)). Her opening scene there (S06) plays, and does not
  play again.
- Overlays: the Gate 61, the Shrine 64, of 256.

The owner has judged the tower's pennant; not yet the fourteen flags after it.

### Rung 4: the gate

**What stock does, and so what ours does:** opaque pictures of the whole doorway, one layer at the doorway's depth, played once.
Its biggest gates have more pictures than its house doors (Alexandria's castle gate 17, the South Gate's 10) and it plays
some of them backwards to shut (the castle gate, 601, 359). The end is either the last picture or no picture at all, where the
open doorway is the room itself (704). Ours is the second kind: four pictures (shut, then 17.5, 35 and 52.5 degrees) at 128,
and the fifth is the room as it was painted, leaves standing open at 70 degrees, for people to walk between.

- **The kit:** a `[[mechanism]]` may now name one of the room's own `[[tile_animation]]` rows
  ([FORMAT](../../ff9mapkit/docs/FORMAT.md#mechanism-optional-repeatable--levers-lamps-and-bells-that-change-the-room)).
  Three things are not as on a stock scene, each held by a test: our pictures all load visible, so the shut door is drawn on
  entry; going back, the open leaves are taken away before the pictures play; and doors are numbered after the flags (rule 7).
- **The pictures:** [`../aerie-campaign/artpass/gate_leaves.py`](../aerie-campaign/artpass/gate_leaves.py), from the room
  rendered with its leaves in four places (`gate.py --swing`). One layer does it, not one for each depth slice as first
  planned: while the gate is shut nobody can be north of it, so nothing has to sort against the leaves.
- **The sound** is stock's: its wooden doors play 633, "Door opening", as the pictures start (207, 353, 356, 902, and 359 at
  Dali, a wooden door of two leaves like ours, which shuts with 1484). The castle gate has its own two, 1441 and 1439.
- **The floor is as it was.** The passage is its own strip of triangles, and the ones from 40 units before the leaves north are
  shut with the gate.

**In the game** ([`bench/gate_bench.py`](bench/gate_bench.py), judged by [`bench/read_gate.py`](bench/read_gate.py)), in a copy
where a player opens and shuts it with a press:

- Shut on arrival, and the floor stops him at the leaves. A press opens it: every picture in order, never two at once and never
  none, about a sixth of a second on its way. A second press shuts it the same way back.
- Open after loading the room again and when the room comes back from a fight; shut after loading it shut. Right from the
  first frame that shows anything, in all three.
- Through the open gate he walks into the Drill Yard.
- Overlays: 65 of 256.

**In the real room** (31710; the owner's word: after the form scene). The gate is shut when the party first comes up the Walk and
all through S11. When Steiner has given his name for the form, the sentry turns to the gate and salutes, and it opens; it is
open on every visit after that ([`../aerie-campaign/checks/play_s11.py`](../aerie-campaign/checks/play_s11.py)).

- **A scene opens it** with a new step, `{ mechanism = "gate" }`: what a press or a menu would run, inside the scene.
- **One flag, `gate_met`, is both** "the scene has played" and "the gate is open". With two, a mismatch would leave a player
  before a shut gate with nothing to open it.
- The bar still leans outside by the east post, as painted: a gate pulled to, not barred.

Rung 0 changed no default and no op. It changed what the kit says: 128 is the commonest rate, not "the game's own", and
two flags are not meant to start on different pictures.

Known gap: the Workspace's Place tab draws `[[layers]]` only, so a moving flag is not in its picture of the room.

## What needs the PC

| Needs it | Does not |
|---|---|
| reading the stock game again (`census.py`) | the kit block and its tests |
| Blender renders: a clean plate over timber, the gate's poses | the pennant's pictures and its patch |
| building any room (its script starts from the game's own template), deploying, looking at it in the game | mock-ups like the one above |

To read the stock game again, on the PC (it only reads the game; Ctrl+C keeps what was read so far):

```
py studies/drawn-motion/census.py --all --no-pictures
```

That takes about a minute and writes `census.tsv` (numbers and names, fine to commit), the same bytes every time. Without
`--no-pictures` it also writes `out/index.html`, a page of every loop and door moving in its place. The page is the game's
art, so `out/` is ignored by git and stays on the PC. It reads the game as it shipped: mods' art is left out, and field
800, which ships a scene for each language, is read from its US one.

## Checked, and not checked

- Checked: the engine rules (read in the source; the timing in rules 5 and 6 replayed step by step), the ripple numbers
  (projected through the room's own camera), the patch and the eight pictures (looked at), the census's reading of a
  scene and a compiled script built with known answers, and of 816 real rooms (70 and 1805 have no scene to read), twice
  with the same bytes. The kit block: `ff9mapkit/tests/test_tile_animation.py` builds a room and plays its files through a transcription of the engine's rules, on a stand-in script and on the game's own.
- Checked in the game: rungs 2 and 3, on one PC: the tower, its copy, the Yard, the Gate and the Shrine, there with a person
  behind the cloth; and the Spur Gate's doors, in a copy and in the real room. The mock-up GIF's colours are slightly reduced by the format.
- Not checked: another PC, and by ear: nobody has listened to the gate's sound. Of stock's flags only 851's were timed
  on the screen; the other numbers are read from the files.
