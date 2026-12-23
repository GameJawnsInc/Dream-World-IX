# What looks wrong in a room, why, and how to mend it

Open this when the owner, or you, can say what looks wrong in a finished picture or in the game. Find the nearest
words in the left column of a table; the last column says where the cure lives and what to copy. What each kind of
room needs from the start is in [kinds-of-room.md](kinds-of-room.md); which faults cost a room twice is in the skill
planning-ff9-zones, references/what-was-done-twice.md.

**Contents**
- How to read the tables; Before you mend anything; Size and scale; People hidden or drawn over things
- Rock and ground; Mist, water and smoke; Light, lamps and shadow; Color and grade; Small details at game size
- Repeated things; Seams, holes and dark lines; Walking, doors and arrivals; One room not matching its neighbor
- Kit defaults that still draw a fault; What the automatic checks catch and miss

## How to read the tables

- **Owner** marks what the owner raised, from a picture or from playing. Those rows come first in their group.
- Where the last column names a single room, the rule rests on little more than that room: a first thing to try.
- Sizes are world units unless they say pixels. A person is 530 tall and 230 wide in a cloak (measured, `people.py`);
  `kit.PERSON`, STYLE.md and ARTPASS.md still say 560.
- A bare script name is in `studies/aerie-campaign/artpass/`, with ARTPASS.md. `run.py`, `walk_room.py` and
  BUILDING.md are in `blockout/` beside it, STYLE.md is in `brief/`, and the Highgale README is one folder up. The
  village README and `artpass/lib.py` are in `studies/village-cave-campaign/`. Italics name a README's heading.
- `kit.cliff` is a builder in `artpass/kit.py`, `lib.canopy` one in the village's `lib.py`. `py tools/zone.py rooms`
  gives a new zone the runner, `art.py`, `people.py`, `walk_room.py` and a thin `kit.py` of its own: there Highgale's
  builders are `K.H.cliff` and so on, and `kit.sunlight` has no `lift=` until you add it. `battle_holes.py`,
  `ringstones.py`, `gorge.py`, `flags.py` and the arena scripts stay in Highgale's folder.
- In a fresh worktree run `py -m ff9mapkit extract-templates` once from `ff9mapkit/` (ten seconds), or `run.py` stops at
  its build step. `out/` is empty there: `run.py --room <key> --only cams` is enough for `art.py window`; `people.py`,
  `seams` and `occlusion` need a render as well, or a dry drawing and `--tag dry`: `run.py --room <key> --only wire,cams`,
  then `art.py dry --room <key> --npz` (for a blockout `py tools/zone.py dry studies/<zone> <key> --npz`).
- `finish --x` is an option of `art.py finish`; any other `--x` is a scene's: `art.py render --room gate -- --fill 0`.

## Before you mend anything

1. Judge the finished picture, not the bare render, at the size the game shows: a walk frame, or the plate at about
   80 percent (224 canvas rows fill 720 rows of the screen). One pixel in four is a second test, for whether a shape
   reads at all; it hides stepped edges. A half-size test finish smears small things and shows no lamp pools (ARTPASS.md).
2. Prove the cause by switching it off in a test render. Most scenes list their switches in `ARGS`, and one that is not
   listed is ignored without a word: `--fill` does nothing in `lift`, `cloister`, `flagstair`, `yard`, `cabin` and
   `tower`. So look there first, and see that the test differs. At the Long Ledge a fill light hid through four test
   renders that no sun reached the room's subject (ARTPASS.md).
3. Try the cure on a full-size test, because the grade answers the whole picture:
   `art.py render --room <key> --spp 48 --res 100 --tag test`, then the room's own finish line from its README section
   with `--tag test` (and `--unlit <tag>` if it has lamps). The bare `finish` grades for a lamp-lit village. What to put
   back afterwards: [SKILL.md](../SKILL.md), *Art pass*, step 5.
4. Look for the same fault in every other room, and in the plans of rooms not built yet, on the same day. The Shrine's
   narrow gap was mended only there, and the owner then met it again in the Windpipe (commit f234f383f).

## Size and scale

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** a doorway, or a prop in the background, looks small beside the character | It was drawn with nobody in the picture. The Shrine's cave mouth was 400 high. | Enlarge the thing and leave the actors as the game draws them (so it was done in all 14 rooms). Run `people.py --room <key>` on the blockout (`--tag blockout`) and again on the art pass's first test, and look at `out/<key>/people.png`. The sizes to use are in [SKILL.md](../SKILL.md). | `gorge.py`: `Gorge.cleft` (now 340 by 620), `SHRINE_SIZE` |
| **Owner:** a gap with a bridge over it looks as if anybody could jump it | The plan fitted both rims onto one narrow canvas, 670 and 400 apart. | Make it at least two persons wide, or let the story call it a jump. Where both rims are floor the plan has to change, so ask the owner first. | Highgale README, *The Offering Shrine* (now 1,174) and *The Windpipe* (now 1,160) |
| An eave, an awning or a bell cuts through somebody's head | It hangs less than about 600 over floor. | Raise it. A hut's eave went from 512 to 800, a lean-to's from 491 to 621. | `lift.py` (`HUT_H`, `GATE_H`), `tower.py` (`LEAN_UP`), `cloister.py` (`build_stall`) |
| A rail is at the knee; a table or a stove is at the chest | It was sized by eye, or for the old 560 person. | Take its height from the size table in SKILL.md, and move what stands on it too. | `yard.py` (`TAFFRAIL`, `FORGE_LOW`), `cabin.py` (`STOVE_H`), `tower.py` (`DESK_LOW`) |
| A stair looks like a few broad slabs | Its treads are too deep for a camera that sees it from the side. | Give more steps. The Watch Steps' long flight went from 7 treads to 12, and is now 9, each rising 50. | `kit.rock_steps(steps=)`, `kit.stair(steps=)` |
| A lone rock looks like a chess piece, a robed person or a tooth | Nothing beside it gives its size, and its top is too neat. | Leave it out first: the Long Ledge tried three stumps in its pinnacle's place, and each looked like some object. Otherwise break it up: `taper=0.7`, `ledges=0.5`, `beds=0.7`, five sides, `vapour=False`, and `flat_top=True` with two broken blocks on its head. A `crown` seen from above is a cut pie. For a camera that looks down on it: half a dozen squared columns stood together, each broken off at its own height. | `lift.py` (`crag`); `windpipe.py` (`build_beyond`, a cliff instead) |
| A building cut off by the picture's edge looks like a heap | The outline is what names a building. | Show it whole or leave it out. | village README, *North Gate*, its follow-up pass |

## People hidden or drawn over things

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** a walker's head and body stick out through the middle of a tall piece he stands behind | The whole piece was one layer at the depth of its foot. | Cut it into depth slices. `finish` does so by default now (`finish --slice-height 80`); finish an older room again. A hand-painted layer has no depth to cut by. | village README, *Depth-sliced front pieces* |
| **Owner:** a shopkeeper is not behind his counter | The same fault, or the counter does not cross the camera's view of him. | Make the counter a sliced front piece 110 or more to his south, high enough to cover him to the belt. At 85 he was still drawn over it, and a half door 290 south of him was the cure (one case). | village README, *Lantern Inn*, its follow-up pass |
| A walker is drawn over a post, a rail or hung cloth that should hide him | It is in the background plate, which is drawn under everybody. | Make it a front piece: `P.piece(index, name, foot)` in the plan, the same index in the scene, `run.py --only wire`, render and finish, then `--only rewire,build,lint,probe`: only that last step writes the new layer. Or move it, or lower it. `art.py occlusion --inset 80` finds such spots. | BUILDING.md; `cloister.py` and `flagstair.py` for things strung over floor |
| A flag, a pennant or a pane lies across somebody's face | No check tests for this. | Work out who stands in its column. On the 28 degree camera a point `h` up covers a walker `d` behind it at his height `h - 0.53 d`. Raise it, or leave those flags out. | `watch.py` (the mirror's post, 560 to 800); `kit.flag_streamer(gone=)` |
| The player hides the thing he is looking at, or one person hides another | They stand one behind the other for a camera that looks north. | Draw the thing beside the zone's middle, or taller than he and his prompt (about 620), and leave the marker alone. Move one of two people in the plan. | `ledge.py` (`CAIRN`, 300 east), `gate.py` (the crest, 110 west) |
| The thing he is looking at is not on the screen | The game shows 398 by 224 pixels round the walker, not the canvas. | Put every subject through `art.py window --room <key> --at "name:x,n,up"` before it is built. | `rainhall.py` (`WHEEL`, 1,270 lowered to 880), `bellloft.py` (`build_view`) |
| A lantern hides its own glow, or a light shaft stops at a post, though the flat picture is right | The piece's slices stand nearer than the light, which is one layer at one depth. | Keep that piece whole (`finish --slice-keep <piece>`), or cut the shaft in strips. | `kit.shaft_spec(strips=)`; ARTPASS.md |
| A walker shows as dots through a trunk | Haze in the render leaves holes in the piece's mask. | Leave haze out of the render, or cut from a second render without it (`finish --passes <tag>`). | village README, *Thornwood Trail* |

## Rock and ground

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| Cliffs look like stacked pillows or rounded rolls | The beds of `kit.strata` have a worn foot and a round top, and `kit.cliff` draws rows 18 high, shaded smooth. | Give the beds square faces and also pass `kit.cliff(step=9.0)`. Harder beds alone did not do it. | copies in eleven room scripts, not in `kit.py`: see under this table |
| A cliff looks like a built wall; a low sunlit one shows a row of dark doorways | Joints cut the beds into blocks; the piers between them stand out and throw wide shadows. | `kit.gale_strata(unjointed=1.0, band=(45, 210), cracks=0.6)`, with `crack_step=14` on a low wall. Judge it full size: a half-size test passed the wrong one. | `THIN` in `gate.py`, `roost.py`, `watch.py`; `gorge.py` (`far_rock`) |
| A ledge's outer edge is a straight polygon, sawn like teeth, or torn like paper at a corner | The plan's line is straight; a lip that climbs is drawn in rows as high as `step`; at a corner the end of a thin sheet shows. | Break the line into blocks 110 to 300 long that stand 8 to 74 out. Keep a lip level, or give its climbing stretch `step=6.0`. Stand a square buttress under a torn corner and cut the sheet back. | `flagstair.py` (`broken_out`), `roost.py` (`LIP_B`), `gate.py` (`buttress`, `off_corner`) |
| An arch's stones look like a cog's teeth | They are square boxes turned to the curve. | Draw wedges that touch. | `ringstones.arch_ring`, as in `roost.py` and `windpipe.py` |
| Paving looks like a tiled yard, or stops along a ruled line | The 'paving' material's own flags are small and even, and the floor's edge is straight. | Lay big uneven flags, and end them past the edge in steps of whole flags. | `kit.flagstones`, `kit.old_court`; `lift.py` |
| Open ground is a flat field with plants spaced like a crop | It has one tone and one spacing. | Let low slabs of the bed break through the soil in patches. | `yard.py` (`build_pavement`) |
| Pines look like laurel, cushion plants like limes, loose stones like eggs, thistles like black marks | The kit's leaves are broad pads, its cushions and stones smooth balls, its thistles darker than the ground. | `import weather` puts `growth.py`'s builders in their place: same places, same random draws. A room that is bare: `growth.along` a cliff's foot, `growth.scatter` over ground nobody walks on. | `growth.py`; `ledge.py`, `roost.py` (`main`) |
| A floor's joints are rows of dashes; a climbing lip ends in little steps | The joint is thinner than the floor's grid. The face's rows end at whole heights and stand out of the floor. | `kit.FINER = 3` (`weather.py` sets it). Press the face's vertices 2 under the floor's height. | `kit.plan_floor`; `ledge.py` (`lower_face`) |
| A ragged black slot where a stair or a pit is cut into a floor | The hole is cut on the floor's grid, and the wall behind stands back under its edge, in the dark. | Face the cut with dressed blocks flush with the opening, their tops 2 over the floor. | `watch.py` (`build_flights`) |
| Bird lime looks like icicles or hung cloth; damp looks like ivy | Strips and round pads have an edge and a thickness. | Paint lime into the rock's own colors, in shade, where white shows. Tint a damp wall and add a few long runs that do not overlap. | `roost.py` (`paint_lime`), `kit.dampen`, `rainhall.py` (`runs`) |

**The square beds** are a function `slabs()` in `cloister.py`, `flagstair.py`, `ledge.py`, `lift.py`, `windpipe.py`
and `yard.py`, and a class `SlabBeds` in `gate.py`, `roost.py`, `shrine.py`, `tower.py` and `watch.py`. Copy
`flagstair.py`'s for `kit.strata` (with `own_strata()` for a face that used the default bedding) and `roost.py`'s for
`kit.gale_strata`, once, into the new zone's own `artpass/kit.py`. The class needs `HardBeds`, just above it, and reads
`ARGS["slab"]` and `ARGS["hard"]`; the big faces take `step=9.0`. To compare, `--slab 0` draws the old rolls (with
`--hard 0` as well in the five rooms that have the class).

## Mist, water and smoke

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| The Mist is flat, striped, or ends on a torn or straight line against the rock | It is a mesh, and a mesh has an edge wherever it meets another. | Paint it in the finish from the render's depth: `--sea level,height,scale,gain[,thick]`. Set `level` + 0.6 `height` at or a little over the scene's own Mist, or patches of that show; `scale` about 1300 for a near bank, 2600 to 5200 for the far sea; two seas with a `/` between, each kept to its own depth and height (`from,to,low`), or one's edge stands as a line in the other. | `look.py` (`sea`), the lines in `final.py` |
| **Owner:** a grayish mist meets a whitish one along a jagged line | A mask built on a polygon falls from 1 to 0 on the polygon's open side. | Blend by distance from that side, over 900. Over 1,500 the open Mist lost its color. | `gorge.py` (`in_gorge`) |
| A drop looks shallow | The rock turns into the pale Mist too high up, so the wall gets lighter as it goes down. | Sink the Mist, keep the rock as rock to about 150 over it, and make the wall darker and bluer with depth. | `roost.py` (`FADE`, `FOOT`), `gorge.py` (`fade_of`, `deep_of`) |
| The Mist, or a cliff's sunlit foot, looks like snow | Small puffs with hard creases; rock already the Mist's color but still in the sun. | Draw longer swells with half the light and shade, every edge soft. Shade a foot before it fades (`kit.cliff(shade=)`). | `ledge.py` (`SEA`, `soft`), `flagstair.py` (`build_faces`) |
| The Mist is one flat field | The calm ring that `feet=` keeps round each rock covers all of it. | Hold the ring to about the rock's own radius, then raise `crease`, `top` and `form`. These are not the kit's defaults. | `SEA` in `cloister.py`, `lift.py`, `flagstair.py`, `yard.py` |
| The Mist lies in even stripes or rows of dunes | Puffs are seen edge-on, or painted bands have one pitch. | Through an opening use `kit.far_mist`. From a low camera paint uneven bands in the camera's own frame. | `bellloft.py` (`build_view`), `tower.py` (`build_sea`, `--uneven`) |
| The Mist is gray at the picture's edge, or pink all over | The first is the finish's vignette, the second a warm grade. | `finish --vignette 0.0`. Tell the materials the grade's warmth: `K.materials(warm=K.SPUR_WARM)`. | ARTPASS.md; `yard.py`, `gate.py`, `tower.py` |
| Smoke is a dark log, or vapor has black creases | The renderer stops after eight clear surfaces, and each lump is two. | Set `S.sc.cycles.transparent_max_bounces = 32` in the room's script; it is not a default. Make the lumps pale, uneven and thinner with distance. | `tower.py` (`plume`), `kit.mist_tower` |
| A white bank or pale stones lie along a cliff's foot; a wisp looks like a pale figure | `kit.mist_foot` lumps stand in a row, one behind another; the wisp stands upright against the Mist's own floor. | Leave both out. Fade the rock over a long height instead (`kit.mist_fade(level, over=4200)` for a far face). A wisp needs dark rock behind it. | `yard.py` (`FAR_FADE`), `windpipe.py` (`--vthin`), `shrine.py` (`build_wisp`, off by default) |
| A puddle looks like a slate tile | The whole flag was darkened, or the water shines by itself. | Darken only a rim of the flag, and light the water as the stone is lit. | `lift.py` (`WET_RING`), `kit.pool_sheet`, `kit.mat_puddle` |

## Light, lamps and shadow

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** light seems to come out of an object (it was a bell) | The patch of sun was right, but the arch that threw it was hidden behind the bell. | Show every patch's opening in the same view, or stop the light with a screen that only the light sees. | `bellloft.py` (`build_shell`, `--sunstop`) |
| The subject is in shade though the brief promises sun | Something on the sun's side covers it (at Highgale a shadow reaches 0.8 of a thing's height), and a fill light hides that. | Render with the fill off. Then change the land round the floor: a notch, a lower terrace, a narrower ridge. The sun may rise or sink 10 degrees (`kit.sunlight(lift=)`), never turn. | `ledge.py`, `roost.py`, `gate.py` (`--knob`); [style-and-briefs.md](style-and-briefs.md) for what the sun gives each side |
| The subject shows its dark side; hung cloth is gray | It faces away from the sun, or hangs on a wall the sun only grazes (Highgale's south walls get a third of its light). | Throw the ground's light back with `kit.ground_bounce`. Hang cloth on a pole and turn it to the sun, which is south-west at Highgale. | `yard.py` (2.4), `lift.py` (the banner) |
| A cloud's shadow looks like darker rock | At its default edge the shadow is all gradient. | `kit.cloud_shadow(edge=0.45)` on a wall, placed on the wall itself. Prove it with `--cloud 0`. | `ledge.py` |
| A flame has a white oven or an icy ring round it | The light stands at the flame, a hand from the stone. | Stand the light 70 to 95 out in the open, soot the stone, and weaken the flame in a dim room. | `rainhall.py` (`build_lights`, `soot`) |
| Pools of lamplight are gray, or hardly show | The lamp's light is added to a plate that is pale blue there. | Lower the three upper numbers of `finish --value-pos` before you raise `--glow-gain`. | ARTPASS.md; Highgale README, *The Rain Hall* |
| A sun patch has stepped edges, or sun lands inside a cave | The roof's lid is a grid, and cliffs are sheets with nothing behind them. | Cut the lid along the opening's own edges, and add a lid that only the light sees. | `windpipe.py` (`build_shell`, `--slots`) |
| A straight line across a floor, light on one side and dark on the other | A soft area lamp stands low over it, and its light begins at the lamp's own plane. | Leave the floor out of what it lights (`light_linking`). | `gate.py` (`CourtBounce`) |
| The room is evenly lit and nothing leads the eye | The grade only ranks the values it is given. Six grades of one render of the Inn gave all but the same picture. | Change the lamps in the scene, then hold the darks down with low `finish --value-pos` numbers. | village README, *Lantern Inn* and *Elder's House*, the follow-up passes |

## Color and grade

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| Short curling worms, burnt patches or navy lines on pale stone; the Mist in whirls of colored dashes | The finish's value curve is steep where a pale room's values lie, so faint grain becomes the strongest thing there is, and the brush strokes then draw it. | `art.py finish --look 2`: broad light and shade moved gently, no strokes. Then give the surfaces something real to show. | `look.py`, `weather.py`; Highgale README, *The finish and the weather* |
| What a room is cut out of is a big brown or violet slab | It is lit by the room's own fill, and the grade lifts whatever is large. | Make it nearly black in the scene (raw light under 0.005), not in the finish. | `bellloft.py` (`--cut`), `windpipe.py` (`--sawn`), `rainhall.py` (`--out`) |
| Everything is ochre or orange | The defaults of `finish` are a lamp-lit village's. | Start from ARTPASS.md's lines: one for outdoors, with the Cloister's three more options, and one for caves and interiors. | ARTPASS.md, step 4 and the note under it |
| Red cloth is maroon, or neon | It streams with the wind, edge-on to the sun; then the grade lifts it. | Let it glow in the 'pane' material, mixed about a third toward gray, and measure it on a full-size test finish. In a new zone blow the wind 45 degrees or more off the sun's way. | `red_cloth` in `yard.py`, `gate.py`, `tower.py`; [style-and-briefs.md](style-and-briefs.md), the wind |
| A color you had accepted moved, though nobody touched it | The grade pulls the whole picture toward its mood rooms, the stock rooms it is matched to. | Measure the accepted colors again on every full-size test, and write the finish options in the commit. | Highgale README, *The Roost*, the follow-up |
| The Mist fills the picture and all else goes dark | The Mist and the sky hold the upper values, so the grade sends the rest to the dark end. | Raise the second and third numbers: `finish --value-pos 0.5,0.85,0.9,0.5,0.5,0.5,0.5`. | Highgale README, *The Signal Tower* |
| The picture is gray | It has nothing of real size with a color. | Plan colored cloth or plants of real size from the start. Adding some late helped the Lift Landing little, and a bluer sky fill made it grayer. | Highgale README, *The Lift Landing*, its weak list |
| Wicker, rope or jars are orange, golden or pink; old wood is nearly black | The grade pushes warm middle tones, and takes a middle gray down. | Start from the kit's corrected colors. | `kit.WICKER`, `kit.PALE_ROPE`, `kit.CLAY`, `kit.OLD_BOARD` |
| A black opening is a blue panel | The sky's fill lights it. | Close it with a box of `#020203`, and put nothing inside. | `gorge.py` (`Gorge.cleft`) |

## Small details at game size

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** tally marks look like the shadow of a window screen | Fifteen equal groups stood in a grid. | Draw few, large, uneven groups, each at least 6 pixels wide and 5 tall. | `kit.hand_tally(size=(100.0, 84.0))` as in `bellloft.py`; `kit.tally_marks` is the grid |
| A clue is a smudge, or a painted name is misread ("STLE" as "STL.F") | It is too few pixels, or flaking broke one stroke. A feather 180 long was 15 screen pixels and still not a feather. | Enlarge it to 10 game pixels or more, or let the look-at's text say it. Do not flake letters. `tools/zone.py check` measures each `[[show]]` row of zone.toml. | Highgale README, *The Long Ledge*, *The Spur Gate* |
| A row of carved figures looks like points | Pointed hoods in the wall's own color have no shape. | Draw round hoods and square shoulders, pale on a dark sunk panel, 12 pixels wide and 20 tall. | `_figure` in `cloister.py` and `rainhall.py` (copies, not in the kit) |
| Whitewash looks like pebbles | `kit.whitewash_dab` lays lumps. | Paint flat strokes of unequal length along the step's edge. | `watch.py` (`nosing`, `paint`) |
| A thing on a side wall is a thin line | This camera sees side walls edge-on: a slot in one was 3 pixels wide. | Put it on a wall that faces the camera, or saw the wall open there. | `rainhall.py` (`build_slot`), `cabin.py` (the sword's rack) |

## Repeated things

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| Roots, posts or bars look like a portcullis, a cage or a fence; trees look like a plantation | They are alike, equally long and evenly spaced. | Use fewer and larger ones, uneven in size, spacing and lean, with some missing. | village README, *Glowworm Hall*, *Cliff Hollow*, *North Gate* |
| Pebbles, flowers or dapples of light look like confetti | Many small single things are spread evenly. | Set drifts of one kind with bare ground between them, and a few big pools of light. | village README, *Old Road*, *Hollowmere Square*; `lib.canopy(sprinkle=)` |
| A reed screen or a roof's underside looks like a lattice | An even weave, or battens lighter than what lies between them. | Use `kit.windbreak`, drawn from the end that puts its rails on the far side from the camera (the Spur Gate went back to it from the woven hurdle that ARTPASS.md still recommends). Make the straw dark and let the rafters fan. | `gate.py` (`--reeds`); village README, *Lantern Inn* |

## Seams, holes and dark lines

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** a strip of terrace peeks out on both sides of a stair | One face began inside the flight's own footprint; the other's end was drawn in and left a gap. | Drop the first face to the lower floor's height there, and put plain rock behind the second. | `gorge.py` (`far_east(top=)`); Highgale README, *The Watch Steps* |
| **Owner:** a battle arena shows seams, holes and back faces | A room's cliffs are open sheets, made for a camera that looks down. | Run `battle_holes.py` on the built map: back faces are red, empty places magenta. Close them with a rock wall behind, and draw props from both sides. | `battle_holes.py`; commit 16c41592e |
| A pale blue sliver shows between two rocks | A sight line passes between two sheets. | `art.py seams` finds it. Lap a floor 5 past the lip below it, run it 100 under the face above, and let faces cross. `kit.cliff` draws its ends in, so run its line on past a wall. | ARTPASS.md, "Look for seams after every change of the land" |
| A pale strip shows, and `art.py seams` counts 0 | The gap shows Mist or far rock, which are surfaces too. | Put plain rock behind every thin pier and every end of a cliff. | `gate.py` (the front's second face); ARTPASS.md |
| A floor's lip or a sawn wall has dark teeth | Land beyond the lip lies at the floor's own height, or each plank ends at a height of its own. | Put that land 24 lower; make the sawn edge one line. | `windpipe.py` (`build_land`), `cabin.py` (`sawn`) |

## Walking, doors and arrivals

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** stock doors have a runway, ours stop you dead | Stock's median door leaves 1,280 of floor to walk on after it fires. | Not mended: the owner parked it until each door is checked for things that would be drawn wrongly over the walker. In a new plan, leave floor past the door's zone. | `studies/aerie-campaign/checks/door_runway_census.py`; commit 9f51abac0 |
| A walker gets into a corner and cannot turn round | The floor there is under 200 wide (125 and 160 at the Shrine; between its posts, 102 wide, the test walk is still held, a player is not). | Widen it, or cut it out of the floor. `tools/zone.py check` lists such places. Walk the room again after any late change of floor or front piece. | commit 9d99a3915 |
| Nobody can tell which way leads on | The opening is as dark as the rock round it, or a plinth runs across it. | Show a lit place through it, make the path paler than all beside it, and keep the doorway open to its floor. | village README, *North Gate* and *Root Stair*; `lift.py` (`build_gate`), `cloister.py` (`build_tower`) |
| On arrival nothing of the subject shows | What the screen holds from the arrival does not reach it. | Drawing cannot mend this. Move the arrival or the subject in the plan, before the scene is built. | Highgale README, *The Rain Hall* (its window table) |
| A press at a thing brings up a person's talk | A person answers from about 400 away. | Keep the floor of a look-at more than that from people: `tools/zone.py check` says how much of it lies nearer. | Highgale README, *The Bell Loft* |

## One room not matching its neighbor

| What it looks like | Why | What to do | Where |
|---|---|---|---|
| **Owner:** the same post stands far back in one room's picture and in the foreground of the next | Each room drew its own version of a shared place. | Draw a shared place in one module that both scenes import. These two rooms keep different lays: the owner was offered one gorge for both, with a farther camera, and did not take it up. | `gorge.py` (`WIDER_SHRINE`, `WIDER_WATCH`) |
| The boss room and its battle arena are not one place | They were made apart, or the room was repainted since. | Bake the arena from the room's own scene, and again after each repaint. | `stormroc_arena.py --rebake` |
| A door or a rail seen from the next room has another size | The numbers are typed by hand in both scripts. | Change both together. | `CABIN_DOOR, HULL_DOOR, TAFFRAIL, FORGE_LOW` in `yard.py` and `gate.py` |
| A finished room's picture changed after work on another | A shared builder changed. | Give the builder a keyword whose default is the old way, then prove each finished room unchanged: `art.py kitcheck --room <key> --against <rev>` for `kit.py`, `art.py dry --scale 4 --npz` before and after for any other shared file. | ARTPASS.md; [SKILL.md](../SKILL.md), *What bites* |
| The look-at's words describe something the picture does not show | The text was written from the brief. | Read every look-at against the finished picture, and change the words. | Highgale README, *The Roost* (the updraft) |

## Kit defaults that still draw a fault

Finished rooms were kept as they were, so the kit's defaults were not changed. Pass these, as those rooms now do:
`kit.cliff(step=9.0)`; `kit.cloud_shadow(edge=0.45)` on walls; `kit.stern_cabin(door=(300, 620), rail=300)`;
`kit.upturned_hull(door=(300, 620))`; `kit.roofed_shrine(posts=420)`; `kit.forge_shed(low=60, snug=True)`;
`kit.flagstones(wet_ring=(50, 0.1))`; `kit.hand_tally(size=(100, 84))`.

## What the automatic checks catch and miss

No check approves a picture. All 14 Highgale rooms had been through these when the owner found one doorway too
small, and `people.py`, written that day, showed doors, roofs and furniture too small in other rooms (merge
70db5f329). After a green run read the walk's frames yourself, then show the owner the picture and say what you doubt.

| Check | What it catches | What it misses |
|---|---|---|
| `art.py seams` | pixels where nothing at all is drawn | gaps that show Mist or far rock (three rooms) |
| `art.py occlusion` | things in the plate that should hide a walker and do not (he is a box 520 tall and 110 wide) | flags across a face, a subject off the screen, sizes; on a test or a dry run it judges by the last full-size finish's pieces |
| `art.py check` | brightness, color and texture outside the range of the mood rooms | whether the picture is good (its own text says so) |
| `art.py mist` | the Mist's color | its shape: a heap of snowballs and one flat field both passed |
| `art.py window` | what the screen holds from each place to stand | what stands in front of it |
| `art.py dry` | holes, hidden walkers and places on the canvas, without Blender, in one to three minutes for an outdoor room (a small test render can be quicker when Blender is free) | light, shadow and tone |
| `art.py kitcheck` | whether a change to `kit.py` moved a finished room | a change in any other shared file; and everything after a commit, unless you name an older revision (`--against`) |
| lint, the probe, `walk_room.py` | arrivals, heights, doors, the right text at a press | how anything looks |
| `people.py` | nothing by itself: it stands people in the picture for you to look at | whatever nobody looks for |
