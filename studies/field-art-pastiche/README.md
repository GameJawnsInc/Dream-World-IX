# Field background art: what could be reused between rooms

A census of all 674 real field backgrounds, run to decide whether new-looking rooms could be assembled
from existing art without painting or image generation. It measures three things: how alike the
cameras are, what the separable pieces of each room are, and how the game itself makes variants of a
room.

**Status: closed, not pursued.** The owner looked at the first bench and dropped the idea. The numbers
below are kept so the question does not have to be measured again.

The census builds no art; it is a measurement, and its outputs regenerate from the user's own install.

Its readers (`censuslib.py`) and its `out/census.json` are still used: the painting guide in
`studies/field-painting/` reads cameras and room pictures through them.

## Run it

From the repo root (about two minutes, six processes):

    py studies/field-art-pastiche/census.py
    py studies/field-art-pastiche/analyse.py
    py studies/field-art-pastiche/sheets.py pairs     # then: props, reuse
    py studies/field-art-pastiche/probe.py 100        # one field, for checking the instrument

Everything lands in `out/` (gitignored: it holds game art). Pixel measures read the base game atlas,
not a mod's upscaled one, because they test pixel identity.

## Findings

### 1. Cameras are very spread out; near-twins are scarce

586 fields have a usable camera and walkmesh. Downward pitch runs from looking up to straight down
(quartiles 1, 14 and 32 degrees); a standing person is 27 to 84 logical px tall (10th to 90th
percentile). There is no house camera.

| A donor room must match the target within | Median donor rooms in other zones | Targets with none | Occluder pieces on offer (median) |
|---|---|---|---|
| pitch 4 deg, size 20% | 16 | 37 | 75 |
| pitch 2 deg, size 10% | 4 | 104 | 19 |
| pitch 2 deg, donor up to 2x larger and shrunk | 12 | 58 | 55 |
| pitch 1 deg, size 5%, similar lens | 0 | 451 | 0 |

Small pieces tolerate a couple of degrees, so moving a prop between rooms has donors for most rooms.
Swapping a wall or an alcove needs the tight match, and three quarters of rooms have no such partner.

### 2. Rooms split into pieces, but the pieces are not whole objects and leave holes

- 3,086 static occluder pieces across 614 rooms (median 4 per room; 60 rooms have none).
- A piece is the part of the scene that can hide a character, not an object. A crate a character
  walks behind is in a piece; its base often stays in the back plate. On a random sheet of 40, about
  a third to a half read as whole objects. The proxy count (outlined, clear of the frame, 4+ tiles)
  is 1,643 and is an upper bound.
- The back plate is cut away under them. Only 15% of piece area has any art behind it, and half the
  pieces have none. Lifting a piece out always leaves a hole to fill.
- 58% of rooms carry blended light or shadow layers, the game's own way to relight a plate.

### 3. The game makes variants by re-rendering, not by toggling layers

- 71 camera views are shared by 2 to 4 fields each (167 fields): the same room in another state.
- Only 7 fields hide a static layer at load. Variants are separate fields, not switched layers.
- Of 96 variant pairs: 8 are small local edits, 13 are one global colour grade (Madain Sari, Cleyra,
  parts of Lindblum and Alexandria castle), 17 are relit in a way no single grade explains, and 58
  are re-rendered with changed geometry and light (ruined Alexandria, Lindblum after the attack).

### 4. The game does not reuse a picture between different views

Tolerant tile matching found 11 field pairs with different cameras that share 20 or more tiles. They
are mostly skies and backdrops behind airship decks, and a few look like false matches. Every other
view is its own render.

## What this means for the routes

| Route | Verdict after the census |
|---|---|
| Add props from another room | Possible for most rooms. Needs the object's base cut out of the donor plate, and has no precedent in the game's own art. |
| Remove a prop | Always needs fill; there is never a clean plate underneath. |
| Regrade a room | A fitted colour grade matches about one real variant in seven. Light and shadow layers are the engine-native tool. |
| Swap walls or alcoves between rooms | Not a general route: too few matching cameras. |
| Make variants by toggling layers | Dead. The game does not work that way. |
| New architecture | Still needs paint or a 3D render. |

Mirroring and cropping a room were not measured here.

## Bench 1: one prop carried between rooms

`bench.py` compiles a recipe (`bench_hideout.toml`) against the install: a barrel from the Madain Sari
kitchen painted into a native fork of the Tantalus hideout, deployed as scratch field 31500.

How the carry works:

- The pixels and the outline are the donor's own. The only change is a resize.
- The resize is the ratio of how tall a person stands at the two spots. The donor side comes from the
  piece's own tile depth, so no floor has to be guessed there (guessing it from the nearest walkmesh
  point was off by a factor of two in this stepped room).
- It is painted only into layers farther than its own floor depth, so the room's nearer layers still
  cover it. It is plate art: a character is never hidden behind it. The script measures how much of
  the prop a character could stand behind and prints it; the recipe's spot scores 0%.

What choosing the prop showed, before anything was deployed:

- Camera match is not the tight constraint. The best-ranked outdoor room had 28 candidate pieces from
  12 matching rooms and none was usable: wrong light (blue Terra, dark Burmecia) or a fragment.
- For the hideout, one piece of 32 candidates was a whole object in matching light, and even that one
  is cut where the donor's stair covers it and where the donor's frame ends.
- No contact shadow comes with a piece; the shadow is in the donor's floor.

The deploy was reverted when the idea was dropped, and the bench was never photographed in the engine.

Reproduce: the commands are in the header of `bench_hideout.toml`, then
`py tools/deploy_field.py studies/field-art-pastiche/out/bench/PASTICHE_BENCH.field.toml --id 31500`.

## Limits of the instrument

- Tile matching only sees reuse on the 16 px grid, and recovers about 55% of tiles in pairs known to be
  the same view. Read its counts as a floor.
- Camera matching says nothing about light direction, which also has to agree.
- "Whole object" is judged by eye on one sheet of 40.
- Same-view pairs are compared against the first field of each group only.
- Two fields decode at the wrong tile size and render garbled (`iftr_map550` is one).
- Nothing was tested in-game. Whether a transplanted prop reads as native is a playtest question.
