# Kinds of room, and the finished room to open for each

Open this to plan or build a room of one of these kinds. An entry holds only what the kind adds to the steps and the
size table in [SKILL.md](../SKILL.md); shapes that read as something else are in [looks-wrong.md](looks-wrong.md).

Contents: arrival; square or hub; lane or shop front; connecting road; stair or levels; ledge or bridge; two rooms
that see each other; cave mouth; cave passage; cave hall or boss; interior; loft; gate; yard; tower; high camera.

- `square`, `lane`, `road`, `trail`, `mouth`, `hall`, `depths`, `lair`, `inn` and `elder` are in the village
  (`studies/village-cave-campaign`); the others are in Highgale (`studies/aerie-campaign`). Each has a `gate`.
- A room's floor is `blockout/plans/<key>.py`, its scene `artpass/<key>.py` and its picture `H?_<KEY>/art/plate.png`.
  Its section in the zone's README has the numbers used here, unless another source is named.
- Copy a finished plan's floor, doors and zones, and take the place of anything that is only drawn from
  `artpass/<key>.py`: at least ten Highgale scenes moved such things (`roost`, `rainhall`, `windpipe`, `cabin`, `shrine`,
  `watch`, `ledge`, `gate`, `tower`, `lift`) and the plans were not updated.
- Cameras are the presets in `blockout/rooms.py`. Rows are canvas rows counted from the top: of 448 the game shows
  224, following the player (`art.py window`; `studies/aerie-campaign/artpass/ARTPASS.md`).
- A front piece is drawn over whoever stands behind it. The audit (`art.py occlusion`) flags floor where some other
  part of the picture stands in front of a walker and would be drawn under him.
- The best pictures are `square`, `road`, `inn`, `elder`, `lair`, `shrine`, `watch`, `roost`, `yard` and Highgale's
  `gate`. That is the writer's judgment; the owner has not ranked them.

## An arrival or landing: the first screen of a zone
- **Camera.** `high` (`lift`) or `ext_wide` (`square`). Choose it with entrance 0: the two make the opening frame.
- **Floor plan.** Put the way they came and the way on in that frame (from `lift`'s jetty the gate's lamp is outside).
  Decide whether the thing that brought them moves; `lift`'s basket is painted and still (the owner, 2026-12-09).
- **Picture.** Give the opening frame one colored thing of real size. `lift` is pale stone, Mist and small flags, and
  its typical saturation (12.7) stays under the game's low mark of 14.4.
- **Went wrong.** In that frame a tower of vapor read as a heap of snowballs, and the puddles as dark tiles.
- **Open.** `lift`; `square` when the party is set down in the middle of a place.

## A village square or hub, also on terraces: the room crossed most often
- **Camera.** `ext_wide` for all three hubs (`square`, `cloister`, `yard`), with a subject in every 384-pixel stretch.
- **Floor plan.** Cut the landmark out of the floor so that people walk round it, and face the arrival toward it
  (`square`). Terraces climb away from the camera, and a side door is turned toward it (15 degrees, `cloister`).
- **Picture.** Let the arrival see the one thing that is lit, lead the eye from the landmark to the way on (`square`'s
  furrow), and light the floor in a few large pools.
- **Went wrong.** Even dapple read as confetti, and a hut cut by the frame had to come out (`square`). On terraces,
  whatever rises above the edge of the next one up stands in front of the people on it: 1,716 of 5,477 spots were
  flagged, and `cloister` gained six front pieces.
- **Open.** `square`; `cloister` for terraces.

## A lane or shop front: a quiet way past homes and a small trade
- **Camera.** `ext`, one screen. `lane` is the only case, and no shop stands on it.
- **Floor plan.** Come in at a side edge and bend to a door at the back that faces the camera. Keep whole houses in
  the frame. Leave at least 245 between the way and anybody beside it (at 212 to 240 the test walk stuck).
- **Picture.** Tip a wide roof back until the door under it shows (5 degrees), and keep lamps and vines off that door.
- **Went wrong.** The pond was a green carpet under full duckweed, and the flattest thing in the picture when bare.
- **Open.** `lane`. For a counter open `inn`; for a stall `cloister`, whose awning falls from 580 to 485: over a head
  at one end, and low enough at the other not to cover people at the door above.

## A connecting road between two moods: the change is felt
- **Camera.** `ext` for `road`, `ext_wide` for `trail`. Both are the village's.
- **Floor plan.** Settle which half belongs to which neighbor and what of it shows at its door (`trail` starts with
  `road`'s fence and ends with `mouth`'s rock). Put something with a story in the middle (`road`'s empty fold).
- **Picture.** Drive all that changes from one number, 0 to 1 along the way (`descent()` in the village's
  `artpass/depths.py`). Grade by hand with `--value-pos`: mood rooms from both sides gave one dull green.
- **Went wrong.** A signpost arm that pointed toward the camera stood in front of up to 17 percent of a walker, so
  arms point across the view. Flowers in five mixed colors read as confetti and are drifts of one kind now.
- **Open.** `road`. `trail` is dark, and the owner has yet to judge the two trunks that hide the player on purpose.

## A stair or a room on several levels: a height the player walks
- **Camera.** `ext` with the levels on a diagonal (`flagstair`), or `ext_wide` (`watch`).
- **Floor plan.** Use `P.terrace`, `P.wall_line` and `P.stair` (step 1 of Highgale's `blockout/BUILDING.md`). Give a
  long flight enough steps: `watch`'s went from 7 to 12, and is now 9 of 50 each.
- **Picture.** Put something on every level; `flagstair`'s lowest is a bare pale third of the picture. Land far below
  shows only in a bottom corner past a brink, and at 1,100 down it is as deep as this camera can see it.
- **Went wrong.** Flag lines across the view gave 906 flagged spots of 2,556, so each line is a front piece. The audit
  accepts a front piece across a face (a flag hung over the sentry's), so look at each person. Where a flight is cut
  into a landing, the landing's near strip is a front piece too (`watch`, piece 12).
- **Open.** `flagstair` for the plan (BUILDING.md's example), `watch` for the picture. `depths` has a flat floor.

## A ledge or bridge over a drop: open air beside the way
- **Camera.** `ext_wide` for `ledge`, `cave` for `depths`, `ext` for the cut bridge at `shrine`.
- **Floor plan.** Make the walk 300 to 440 wide. A rail on the camera's side is a front piece of its own (`ledge`, piece
  10); a short jetty can have one on the far side only (`lift`). `Stage.ground(deck=)` keeps the drop open under it. A gap
  nobody may cross is two persons wide, 1,060 and more: the owner sent back 670 (`shrine`) and 400 (`windpipe`,
  f234f383f).
- **Picture.** Keep the walk paler than all round it. A lip shows 40 to 70 rows of what is under it, never the bottom,
  and there is no sky, so fade the rock into the fog's color by canvas row.
- **Went wrong.** The wall behind the planks shaded them, and a fill light hid that until a render without it. A lone
  rock in fog read as a robed figure. Crystals at a wall's foot stood in front of 16 percent of a walker (`depths`).
- **Open.** `ledge`. The `[[jump]]` over its break is planned, not built, and no finished room has one.

## Two rooms that see each other: a place is seen before it is reached
- **Camera.** Choose both from the real distance. Two 384-wide canvases could not both show a gap of two persons, so
  `watch` moved to `ext_wide` after its blockout was done (ac3f3485b).
- **Floor plan.** Before either blockout, write one table, in one set of coordinates, of everything both rooms show.
  When a number in it changes, change both plans: those of `shrine` and `watch` still hold the first, narrow gorge.
- **Picture.** Draw what both show in one module that both scenes call (`artpass/gorge.py`), or finish the seen room
  first and line the other up by the shared door (`Camp` in Highgale's `artpass/gate.py`). For a house, repeat inside
  what the outside shows: boards, door, each window's bearing, chimney (`inn` and `square`).
- **Went wrong.** Over a 700 wall you see the ground beyond from above, and a tower 8,300 behind it is off the canvas.
  Sizes kept in two files must be changed twice (`CABIN_DOOR` and three more, in `gate.py` and `yard.py`).
- **Open.** `shrine` with `watch` across a gap, `gate` with `yard` over a wall, `square` with `inn` for a house.

## A cave mouth: a last rest outdoors and a first look in
- **Camera.** `ext`, the opening a little off the middle. `mouth` is the only whole room of this kind.
- **Floor plan.** Run the passage along the camera's line (`roost`: within 17 degrees), or its wall hides the floor.
  Make the opening 340 by 620 or larger (the owner found 400 high small, `shrine`). Camp and save go to one side.
- **Picture.** Show a sign of the inside beyond the door's zone (176 small glowworms, three crystal clusters), and
  shade the cliff so that the opening holds the eye. Fire and lantern are light layers of their own.
- **Went wrong.** A black hole said nothing, and 600 larger glowworms ran together into flat slabs. The root curtain
  and the rim's stones gave 71 flagged spots. Beds jointed from end to end read as masonry.
- **Open.** `mouth`; `shrine` and `roost` for an opening in the side of another room.

## A cave passage: a way through with one obstacle
- **Camera.** `cave`: in at the bottom of the picture and out through the back wall (`windpipe`), or the other way round
  when the way goes down (`depths`).
- **Floor plan.** Fix the gap's width first, because the plank, the lever and the look-at zones move with it
  (`windpipe`). A chest keeps the player 256 away, so a front piece nearer to it than that covers nobody (`depths`).
- **Picture.** Without lamps, cut slots in the roof so that the sun lands on what the player must notice (`windpipe`:
  the carved bird, the plank, the lever). Keep carvings on the back wall under 1,300 up; the frame ends at 1,400.
- **Went wrong.** The view out of `windpipe`'s far mouth ended in fog 4,800 away, so the rock beyond was never seen.
  Brown roots on brown earth before a brown cliff are mud (`depths`).
- **Open.** `windpipe` for a gap, a lever and light from above; the upper two thirds of `depths` for a winding path.

## A large cave hall or boss chamber: the big picture, or the fight
- **Camera.** `cave` for `hall` and `lair`, `ext_wide` for `roost`, a nesting ground under the open sky.
- **Floor plan.** Keep one open floor (`lair`: radius 1,150), bare where boss and party stand, with the subject beyond
  its back edge facing the way in. Lay the trigger across the whole width; a ring round the boss can be avoided.
- **Picture.** Use one light that belongs to the place (a stone, 2,700 glowworms), let daylight be one pool behind the
  player, keep the cut-away rock dark, and lead the eye along the floor (`lair`'s nine roots). Make the falloff with
  the scene's lamps; the grade evens it out unless `--value-pos` holds it.
- **Went wrong.** Crystals at `hall`'s walls stood in front of up to 25 percent of a walker. `lair`'s arch was at head
  height (its crown is 765 now). `roost`'s nest on a pillar of 1,100 was above the frame from everywhere (820 now). A
  prize painted into the plate glows on after it is taken (`lair`).
- **Open.** `lair` for a boss, `hall` for a cave to cross, `roost` for a boss out of doors. A boss room's scene is built
  again with `--battle 1` for its battle map (village README, "The boss arena"). The staged entrance the owner asked for
  is on a branch that was never merged (3a3caafd3; village `HANDOFF.md`, note 2). Saves: planning-ff9-zones,
  references/fights-and-rests.md.

## A cut-away interior: a home, shop or hall where people stand close
- **Camera.** `int`, the front wall sawn to a stub; the light still needs wall and roof (`S.mb(..., camera=False)`).
- **Floor plan.** Put the door due south with its zone 250 to 300 deep on the doorstep, and large things along the
  wall (the round rooms are 920 and 1,080 in radius). A keeper behind a counter needs `P.island`, or the engine moves
  him; stand nobody due south of him (`inn`).
- **Picture.** A door in a side wall is 13 pixels wide, so saw a side passage open (`rainhall`) and hang whatever must
  be read on the back wall, low. Give each its own light: warm lamps in `inn`, cold dusk and one candle in `elder`.
- **Went wrong.** From `rainhall`'s door the bell and the trough show and its great wheel does not. `cabin`'s crest had to
  shrink and move into the speakers' rows (178 to 401). `inn`'s side stall showed its keeper beside his counter until a
  half door closed it.
- **Open.** `inn` for a shop, `elder` for a home, `cabin` for a room made for one scene, `rainhall` for a hall.

## A loft or room that looks out: where the story goes next, seen from inside
- **Camera.** `int`, the floor at 330 so that the stair can run down at the front. `bellloft` is the only case.
- **Floor plan.** Hang the big thing clear of the view (the bell covers one of three arches). Keep a look-at spot 400
  and more from anybody who talks: at 396 the person answered instead of the telescope.
- **Picture.** There is no sky, as the horizon is 75 rows above the canvas. Place the far thing with `art.py window
  --at`: the tower stood in rows 28 to 46, cut off at the telescope, and now stands nearer, in rows 63 to 85.
- **Went wrong.** The brief wanted sun through arches that look north, which get none. A patch of light whose opening
  was hidden seemed to come from the bell (the owner). The wall under the floor is a blank bottom fifth.
- **Open.** `bellloft`.

## A gate: who may pass, and what lies beyond
- **Camera.** `ext` in both zones, the opening facing the camera.
- **Floor plan.** Leave 500 to 600 between the posts. To bar the way with a person, stand him in the opening, lock the
  door on the same story flag, and give him a second spot aside for later (the village's).
- **Picture.** Give it leaves, a bar, signs of a watch and a lit place beyond. Make the leaves a front piece of their
  own, so that they can be shut later: the Spur Gate is, until its first scene is over, and then swings open in four
  pictures (`artpass/gate_leaves.py`). Put a name on its own board, in whole letters at least 80 high.
- **Went wrong.** The village's arch had no leaves and dark wood behind it, and led nowhere; its posts, fence, notice
  board and trough gave 143 flagged spots. In Highgale, rock on the floor's edge stood in front of 46 percent of a
  walker (it is 110 back now), and the frame where the sentry's scene starts shows no camp over the wall.
- **Open.** Highgale's for the picture, the village's for a way barred by a person.

## A yard: an open working place with many people
- **Camera.** `ext_wide`, one level. `yard` is the only case.
- **Floor plan.** Put everything tall beyond the floor's far edge (one thing flagged in 5,585 spots). Leave a wide way
  past people by the edge (at 106 the test walk gave up), and stagger people in a row, or this camera stacks them.
- **Picture.** Turn long things 10 to 15 degrees off north so that their length shows; square on, the hull read as a
  dome (d23564b54). Mark the edges, and wear paths where people walk.
- **Went wrong.** The hull shows the camera its shaded side, so settle which way the subject faces with the sun in
  mind. A worn band round a swept middle read as a mat. Doors 450 high were lower than a person and are 620 now.
- **Open.** `yard`. Its later states, `HG_YARD_H` and `HG_YARD_E`, are planned, not built.

## A tower on the low camera: height, seen from its foot
- **Camera.** `low`: pitch 6, 9,000 away, fov 22; at 4,500 the engine clipped the player. `tower` is the only case. The
  floor is a thin band: 1,000 of depth are 12 rows of the picture with the floor at 0 and 35 where this room stands, at
  -1,400 (55 on `ext`), so let the walk run across it.
- **Floor plan.** Stand the whole room at -1,400, so that the game shows rows 224 to 447 from everywhere, the tower
  whole. At 0 the mirror was never on the screen (32313e88c). A ladder needs floor at its top; `tower` has none.
- **Picture.** That frame has no sky (the horizon is row 127), so Mist or land fills it behind the tower. If the room
  is turned, turn the sun and the wind with it (`tower` looks east).
- **Went wrong.** Rows 0 to 223 are never seen and still weigh in the grade (hence `--value-pos`). A part that will
  move needs a second render. The player stood in front of the log book until its desk moved 200 aside.
- **Open.** `tower`, the lower half of its picture.

## A high camera: looking down past an edge
- **Camera.** `high`, pitch 48, the steepest of ours that has been walked (the game's own go to 90: planning-ff9-zones,
  references/stock-zones.md). `lift` is the only case.
- **Floor plan.** Only tops and walls that look south show: a winch house cut into a west-facing cliff was a line, and
  became a bay in the back wall. Little stands in front of a walker (15 flagged spots of 1,560).
- **Picture.** The floor is half the picture. Give it large uneven slabs, a worn way, damp places and one long shadow, and
  let the paving run past the floor's ruled edge and end in steps of whole flags, against bare rock a flag lower. Hang
  things well above a head (the banner's foot is 840 up).
- **Went wrong.** Cloth flat on the back wall came out gray, so it hangs from a pole turned to the sun. The vignette
  grayed the Mist at the picture's edge; `--vignette 0.0` cured it.
- **Open.** `lift`.
