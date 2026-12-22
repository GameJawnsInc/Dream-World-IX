---
name: building-ff9-zone-rooms
description: Build one from-scratch room of a zone in Blender on the field's exact camera, first as a blockout and then as a finished picture. Use when working in `studies/<zone>/blockout/` or `artpass/` (plans, scenes, `run.py`, `hm.py`, `art.py`, `people.py`, `kit.py`, `walk_room.py`), blocking out a room, writing a zone's style guide or a room's brief, doing an art pass, a polish pass or a room's later state, giving a room to an agent, or when a room's picture looks wrong (props too small beside a person, a gap that looks jumpable, somebody drawn over a post, rock like pillows, Mist like snow, light from nowhere, marks nobody can read). Covers the size table for a 530-unit person, the steps and checks of both stages, how many final renders a room gets, what each kind of room needs, a symptom index, and what the automatic checks do not see. The plan of the zone is `planning-ff9-zones`; spacing and facing are `laying-out-ff9-fields`; hand-painted art and the camera math are `authoring-ff9-scenes`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Building one room of a zone

A room is made twice. The **blockout** puts the right floor at the right heights on the field's exact camera, with the room's
shapes, doors, people and look-at spots, and is walked in the game. The **art pass** replaces the picture and nothing else. The full
procedures are `studies/aerie-campaign/blockout/BUILDING.md` and `studies/aerie-campaign/artpass/ARTPASS.md`; this page is their
order, the numbers they lack and what they learned too late. In a zone made with `tools/zone.py`, the same commands stand in that
zone's own folder.

## Sizes, for a person 530 tall and 230 wide

Older documents say 560 (STYLE.md, ARTPASS.md, `kit.PERSON`, `planlib.py`). Build to 530, and take no size from a builder's default
without looking: some are kept small so that finished rooms do not change.

| Thing | Size | Thing | Size |
|---|---|---|---|
| door or cave mouth | 300 to 340 wide, 620 to 660 high | table, counter | 280 to 300 |
| roof edge, awning, hung thing over floor | 600 and up, never under 580 | seat | 180 |
| rail, parapet | 330 to 360 | bed | 550 long |
| stair | risers 50 to 65, treads about 100 | a grip, a lever | no higher than 565 |
| a way to walk | 200 wide and more | a gap nobody may cross | 1,060 and more |

## Blockout

1. Read the room's row in `zone.toml`, its paragraph in the zone's README, the rooms its doors lead to, and one finished room of
   the same kind ([references/kinds-of-room.md](references/kinds-of-room.md)).
2. `py tools/zone.py rooms studies/<zone> <key>` writes a plan, a scene and a logic file that already hold together. Draw the
   real floor in `blockout/plans/<key>.py`; run it until it prints no WARNING. Mark in it every spot the room's scenes need.
3. Name every front piece now: whatever a walker can pass behind, and **whatever is strung, roofed or hung over floor**.
4. `blockout/hm.py wire --room <key>` and `cams`, then `artpass/art.py window --room <key>`: is the room's subject on screen from
   the doors and from the place where it is looked at? Move it now if not.
5. Build the scene from the size table. `py tools/zone.py dry studies/<zone> <key>` draws it in seconds without Blender. Then
   `blockout/run.py --room <key>`, and look at `out/<key>/overlay.png`.
6. Before you call it done:
   - `artpass/art.py occlusion --room <key> --tag blockout --inset 80`, and give each red spot a front piece, a lower thing or
     another place;
   - `artpass/people.py --room <key> --tag blockout`, and look at a person in every door, under every roof, beside every rail;
   - `py tools/zone.py check studies/<zone> --room <key>` (narrow ways, talk reach, doors, the leader).
7. Deploy it to its own id, and walk it: every arrival, every spot, every press, every door both ways.

## Art pass

1. Read the style guide and the brief. Put the brief's ranked items through its checks before building any of them
   ([references/style-and-briefs.md](references/style-and-briefs.md)): most of Highgale's asked for light or a view that the sun
   or the window could not give.
2. Ask what exists: `py tools/zone.py builders <word>`. Read the last two rooms' notes. Give everything new its own random stream
   and a switch whose zero returns the old picture.
3. Compose without light: `art.py dry --room <key> --npz`, then `occlusion` and `seams` with `--tag dry`.
4. Test small (`render --spp 24 --res 50`), then **one full-size test** (`--spp 48 --res 100 --tag test`) through the whole
   finish. Judge rock, wood, lamps, accent colors and small marks there, at the game's size: a half-size test hides them all.
5. **Walk the room on that test's plate before a final is spent.** The faults that cost a final were ones only the game shows.
6. Finals at 160 samples: **three a room at most**. A lamp that lights the picture costs two, so finish all that stands near a
   lamp first. Write the render and finish options in the commit.
7. `check`, `seams`, `occlusion --tag art`, `people.py`; `run.py --only rewire,build,lint,probe`; deploy; walk; read the frames.
8. Read every look-at text and every line that names something against the finished picture. Change the text, or the picture.
9. Write what this room taught into the zone's procedure and kit, not only into its notes.

## What bites

- **`run.py` with no `--only` writes the blockout's picture over finished art.** A new zone's runner refuses; Highgale's and the
  village's do not. A test finish overwrites the room's `art/` too: put it back from git afterwards.
- **A change to a shared builder changes rooms already done.** Add an option whose default is the old look, and prove it with
  `art.py kitcheck --room <key> --against <commit before the change>`. Without `--against`, a run after your commit compares the kit
  with itself.
- **A cure copied into a room is not in the kit.** The square rock beds live in eleven Highgale scripts and in no library: put one
  copy in the new zone's kit before its first cliff.
- **The layout probe ignores floor heights.** On a room with levels its off-screen warnings are wrong; use `overlay.png` and
  `art.py window`.
- **A painted flag that moves is cut out of the plate after every finish** (`artpass/flags.py --room <key>`; the Signal Tower's red
  pennant first, `artpass/tower_pennant.py`). Skip it and a still flag shows behind the moving one. Highgale's are in the tower
  and the yard.
- **The renderer stops after eight clear surfaces.** Set `S.sc.cycles.transparent_max_bounces = 32` wherever smoke, vapor or Mist
  overlap, or they come out black.
- **Two rooms that show each other** draw the shared place from one module (`artpass/gorge.py` is the example), never twice by hand.
- **A later state** is the same scene with some pieces changed and other light. Build the first so that those pieces come apart,
  and render both in one sitting.
- **A room's battle arena** is baked from its finished art, and again after every repaint: `authoring-ff9-battles`, and
  planning-ff9-zones, references/fights-and-rests.md.
- One Blender at a time, one game for everybody, `out/` is not in git.

## Done

- From each door, and from each place where something is looked at, the room's subject is in the window.
- A stranger shown a game frame can name every prop. Nothing is the wrong size for the person beside it.
- Every text agrees with the picture. A room that shows this one, or is shown in it, agrees with it.
- Seams 0, occlusion explained, lint clean, the walk passed after the last change of floor or front piece.
- What is still weak is at most three things, each written as "the owner decides" or "never on screen".
- The owner has walked it. Until then say so, and do not call it finished because the checks are green: they were green
  before every fault in [references/looks-wrong.md](references/looks-wrong.md).

## Boundary

Owns: one room's blockout, picture and checks, and a zone's style guide. Not: which rooms there are and when to stop polishing
(`planning-ff9-zones`), scenes and texts (`writing-ff9-zone-stories`), TOML keys (`ff9mapkit/docs/FORMAT.md`), painting by hand
over a render (`studies/field-painting/GUIDE.md`), moving flags and doors (`studies/drawn-motion/PLAN.md`), deploying
(`deploying-ff9-mods`), the test harness ([[project-ff9-test-harness]]).

## Additional resources

- [references/style-and-briefs.md](references/style-and-briefs.md): the style guide's contents, the brief's parts, the checks on both
- [references/kinds-of-room.md](references/kinds-of-room.md): what a hub, a stair, a ledge, a cave, an interior or a tower needs, and which room to open
- [references/looks-wrong.md](references/looks-wrong.md): from what you see to its cause and cure
- `studies/village-cave-campaign/README.md`, *For the art pass* and *Depth-sliced front pieces*: the tools and why pieces are sliced
