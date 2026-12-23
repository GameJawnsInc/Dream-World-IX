---
name: building-ff9-zone-rooms
description: Build one from-scratch room of a zone in Blender on the field's exact camera, first as a blockout and then as a finished picture. Use when working in `studies/<zone>/blockout/` or `artpass/` (plans, scenes, `run.py`, `hm.py`, `art.py`, `people.py`, `kit.py`, `walk_room.py`), blocking out a room, writing a zone's style guide or a room's brief, doing an art pass, a polish pass or a room's later state, giving a room to an agent, or when a room's picture looks wrong (props too small beside a person, a gap that looks jumpable, somebody drawn over a post, rock like pillows, Mist like snow, light from nowhere, marks nobody can read). Covers the size table for a 530-unit person, the steps and checks of both stages, how many final renders a room gets, what each kind of room needs, a symptom index, and what the automatic checks do not see. The plan of the zone is `planning-ff9-zones`; spacing and facing are `laying-out-ff9-fields`; hand-painted art and the camera math are `authoring-ff9-scenes`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Building one room of a zone

A room is made twice. The **blockout** puts the right floor at the right heights on the field's exact camera, with the room's
shapes, doors, people and look-at spots, and is walked in the game. The **art pass** replaces the picture and nothing else. The
full procedures are `studies/aerie-campaign/blockout/BUILDING.md` and `studies/aerie-campaign/artpass/ARTPASS.md`; this page is
their order, the numbers they lack and what they learned too late. The pictures are rendered in Blender, not painted by hand.

Every `blockout/...` and `artpass/...` command below is run from the repo root as `py studies/<zone>/blockout/...`. A zone made
with `tools/zone.py` has the same commands in its own folder.

## Sizes, for a person 530 tall and 230 wide

That is Freya and Steiner, measured in the game. Another cast has another size (Vivi stands about 350, Quina 455 and as wide):
`py tools/zone.py sizes vivi quina` reads it off the models. Then scale what a person touches or sits on, make doors 90 higher
than the tallest and 70 wider than the widest who walk through, ways wide enough for the widest, and give `people.py` their
`--tall` and `--wide`.

Older documents say 560 (STYLE.md, ARTPASS.md, `kit.PERSON`, `planlib.py`). Build to 530, and take no size from a builder's
default without looking: some are kept small so that finished rooms do not change.

| Thing | Size | Thing | Size |
|---|---|---|---|
| door | 300 wide and 620 high at least, to 340 by 660; an arch to 440 by 880; a cave mouth from 340 by 620; a gate 500 to 600 between its posts | table, counter | 280 to 300 |
| roof edge, awning, hung thing over floor | 600 and up, never under 580 | seat | 180 |
| rail, parapet | 300 to 360 | bed | 550 long |
| stair | risers 50 to 65, treads about 100 | a grip, a lever | no higher than 565 |
| a way to walk | 200 wide and more | a gap nobody may cross | 1,060 and more |

## Blockout

1. Read the room's row in `zone.toml`, its paragraph in the zone's README, the rooms its doors lead to, and one finished room of
   the same kind ([references/kinds-of-room.md](references/kinds-of-room.md)).
2. `py tools/zone.py rooms studies/<zone> <key>` writes a plan, a scene and a logic file that already hold together; a later
   state's plan takes over its base room's floor. It writes a file once (only `campaign.toml` again each time): what changes in
   `zone.toml` afterwards you carry over yourself, and `zone.py check` names what no longer agrees. (Highgale and the village
   keep their rooms in `blockout/rooms.py`, so there it refuses: see *A later state* below.) Draw the real floor in
   `blockout/plans/<key>.py`. Mark in it every spot the room's scenes need, and let the floor go on past each door's zone: ours
   stop the player dead, and the owner noticed ([references/looks-wrong.md](references/looks-wrong.md), *Walking, doors and
   arrivals*).
3. Name every front piece now: whatever a walker can pass behind, and **whatever is strung, roofed or hung over floor**.
4. `blockout/hm.py wire --room <key>` and `cams`, then `artpass/art.py window --room <key> --at "subject:east,north,up"` (or a
   `[[show]]` row and the zone's check): is the room's subject on screen from the doors and from the place where it is looked
   at? Move it now if not. Then give every person and look-at of the plan its row in `<NAME>/<name>.field.toml`, by the same
   name: `[[npc]]` with a preset or a model and a line, `[[event]]` with `trigger = "action"`, `once = false` and a message. A
   door that waits for a flag gets a `[[gateway]]` row with its name and the flag. Without its row the build refuses a look-at,
   draws a person as a copy of the player with only a warning, and leaves a door open without a word (BUILDING.md, step 2).
5. Build the scene from the size table. `py tools/zone.py dry studies/<zone> <key>` draws it in seconds without Blender; with
   `--npz` the first two checks of step 6 already work on that drawing, with `--tag dry`. Then `blockout/run.py --room <key>`,
   and look at `out/<key>/overlay.png`.
6. Before you call it done:
   - `artpass/art.py occlusion --room <key> --tag blockout --inset 80`, and give each red spot a front piece, a lower thing or
     another place;
   - `artpass/people.py --room <key> --tag blockout`, and look at a person in every door. It stands them at doors, arrivals,
     look-at spots and people; add `--at east,north` for a spot under each roof and beside each rail;
   - `py tools/zone.py check studies/<zone> --room <key>`: spots and look-ats off the floor, a floor that leaves the picture,
     narrow ways, doors and the flags on them, how much of a look-at's floor lies within a person's reach, the leader, and
     whether `scene.toml` and `walkmesh.obj` still say what the plan says.
7. Write the room's spots into `SPOTS` in `blockout/walk_room.py` (with none it tests no spot and no press, and still passes).
   Deploy the room (`.claude/rules/zone-work.md` has the line) and walk it,
   `HG_ROOM=<key> py tools/play.py studies/<zone>/blockout/walk_room.py`: every arrival, every spot, every press, every door
   both ways.

## Art pass

1. Read the style guide and the brief. Put the brief's ranked items through its checks before building any of them
   ([references/style-and-briefs.md](references/style-and-briefs.md)): most of Highgale's briefs asked somewhere for light or a
   view that the sun or the window could not give. Make the room's paint brief once, for `finish` and `check` stop without it:
   `py studies/field-painting/brief.py studies/<zone>/<NAME>/<name>.field.toml --mood <the brief's real rooms> --out studies/<zone>/out/<key>/paint_brief`.
   It reads two files that are not in git; `studies/field-painting/measure.py` and `studies/field-art-pastiche/census.py` write
   them from the installed game.
2. Ask what exists: `py tools/zone.py builders <word>`. Read the last two rooms' notes. Give everything new its own random
   stream and a switch whose zero returns the old picture.
3. Compose without light: `art.py dry --room <key> --npz`, then `occlusion` and `seams` with `--tag dry`.
4. Test small (`render --spp 24 --res 50 --tag test`), then **one full-size test** (`--spp 48 --res 100 --tag test`) through the
   whole finish. **Always name the tag**: without it a test is called `art` and overwrites the last final's render, which is not
   in git. In Highgale the renders, the finish options and all that follows a finish are one row a room in
   `artpass/final.py` (`--list`), and `finish --look 2 --flat 1 --tag test` tries options without touching the room's art. For
   a new zone start from ARTPASS.md, step 4, and have the scenes `import weather` (`look.py`, `weather.py`, `growth.py`): that
   gives natural stone. Without them the finish paints brush strokes, which on pale stone came out as worms. Judge rock, wood, lamps, accent colors and small marks there, at the game's size: a half-size test hides
   them all.
5. **Walk the room on that test's plate before a final is spent.** Several finals went on faults such a walk shows. Afterwards
   put the room's `art/` and scene.toml back from git, delete any extra `front_*__NN.png`, and delete the test's
   `out/<key>/pieces.json` and `light_layers.json`, or the next `rewire` writes them into the room.
6. Finals at 64 samples (160 look the same once finished), **three a room at most**. A lamp that lights the picture costs two,
   so finish all that stands near a lamp first. Write the render and finish options in the commit. A small correction that
   moves no light is not a new final: `final.py --room <key> --fix x0,y0,x1,y1` renders that window and lays it into the rest.
7. `artpass/final.py --room <key> --only finish` does the finish and all of this step up to the probe, in order. By hand: after
   every finish, first `art.py shaft --room <key>` if the scene has shafts of light or a flare, then the moving flags
   (below): the finish has wiped both. Then `check`, `seams`, `occlusion --tag art --inset 80`, `people.py`;
   `run.py --room <key> --only rewire,build,lint,probe`; deploy; walk; read the frames.
8. Read every look-at text and every line that names something against the finished picture. Change the text, or the picture.
9. Write what this room taught into the zone's procedure and kit, not only into its notes (`studies/<zone>/rooms/<key>.md` in a
   new zone; in Highgale and the village the room's section of the README).

## What bites

- **`run.py` with no `--only`, and `hm.py finish`, write the blockout's picture over finished art.** A new zone's refuse;
  Highgale's and the village's do not.
- **A change to a shared builder changes rooms already done.** Add an option whose default is the old look, and prove it. For
  `kit.py`: `art.py kitcheck --room <key> --against <commit before the change>` (without `--against`, a run after your commit
  compares the kit with itself). It swaps that one file, so for `gorge.py`, `ringstones.py`, the village's `lib.py`, or
  Highgale's kit used from another zone it always answers THE SAME: there compare `art.py dry --room <key> --scale 4 --npz`
  before and after, array by array.
- **A cure copied into a room is not in the kit.** The square rock beds live in eleven Highgale scripts and in no library: put
  one copy in the new zone's kit before its first cliff.
- **The layout probe ignores floor heights.** On a room with levels its off-screen warnings are wrong; use `overlay.png` and
  `art.py window`.
- **A painted flag that moves is cut out of the plate after every finish**, or a still flag shows behind the moving one. The
  tower, after `shaft`: `tower_nomirror.py`, `tower_pennant.py`, `flags.py --room tower`. The yard:
  `flags.py --room yard --bare <its plate painted with --flags 0>`. The gate: its flag the same way, then `gate_leaves.py`,
  the pictures of its doors opening. The full lines stand at the head of each room's section in
  Highgale's README; "nothing done" can mean that the step before was missed.
- **The renderer stops after eight clear surfaces.** Set `S.sc.cycles.transparent_max_bounces = 32` wherever smoke, vapor or
  Mist overlap, or they come out black.
- **Two rooms that show each other** draw the shared place from one module (`artpass/gorge.py` is the example), never twice by
  hand.
- **A later state** is the same scene with some pieces changed and other light. Build the first so that those pieces come apart,
  and render both in one sitting. In Highgale none is built yet: give the room its row in `blockout/rooms.py` (`state_of` names
  its base, `exits` all its doors), take its `id` and `name` out of `zone.toml` (the tool refuses the zone while both state them),
  add a `[[field]]` block to `campaign.toml`, copy the base room's plan, scene and logic file, and give every door that leads to
  the base its `later` row (`zone.py check` names the doors and the row; planning-ff9-zones, references/what-a-room-can-do.md,
  *Ways through*). No neighbor's floor or doorway changes, unless the changed room gets a door of its own (the later Shrine's
  bridge). A copied logic file has the old room's gates; one that `zone.py rooms` wrote has not, and the check says which are
  missing. It has the old room's flags too: a chest, a find or a scene that both rooms have keeps its flag, number and all, or
  the player has it twice (`lint-campaign` warns of such a pair: here it is right). What is new takes one of the new room's own.
  The room walk goes through such a door once for each of its turns: it raises the flag, expects the later room and
  clears the flag again. (Tested against a stand-in for the game: no room had such a door yet, so look at the first one's pictures
  yourself.)
- **A room's battle arena** is baked from its finished art, and again after every repaint: `authoring-ff9-battles`, and
  planning-ff9-zones, references/fights-and-rests.md.
- One Blender at a time, one game for everybody, `out/` is not in git.

## Done

- From each door, and from each place where something is looked at, the room's subject is in the window.
- A stranger shown a game frame can name every prop. Nothing is the wrong size for the person beside it.
- Every text agrees with the picture. A room that shows this one, or is shown in it, agrees with it.
- Seams 0, occlusion explained, lint clean but for its warning that a flag which another room sets is never set here (right for a
  person, a look-at, a menu row or a door that waits for one; a scene and a `later` row never get it), the walk passed after the
  last change of floor or front piece.
- What is still weak is at most three things, each written as "the owner decides" or "never on screen".
- The owner has walked it. Until then say so, and do not call it finished because the checks are green: they were green
  before nearly every fault in [references/looks-wrong.md](references/looks-wrong.md).

## Boundary

Owns: one room's blockout, picture and checks, and a zone's style guide. Not: which rooms there are and when to stop polishing
(`planning-ff9-zones`), scenes and texts (`writing-ff9-zone-stories`), TOML keys (`ff9mapkit/docs/FORMAT.md`), painting by hand
over a render (`studies/field-painting/GUIDE.md`), moving flags and doors (`studies/drawn-motion/PLAN.md`), deploying
(`deploying-ff9-mods`), the test harness ([[project-ff9-test-harness]]).

## Additional resources

- [references/style-and-briefs.md](references/style-and-briefs.md): the style guide's contents, the brief's parts, the checks on
  both
- [references/kinds-of-room.md](references/kinds-of-room.md): what a hub, a stair, a ledge, a cave, an interior or a tower
  needs, and which room to open
- [references/looks-wrong.md](references/looks-wrong.md): from what you see to its cause and cure
- `studies/village-cave-campaign/README.md`, *For the art pass* and *Depth-sliced front pieces*: the tools and why pieces are
  sliced
