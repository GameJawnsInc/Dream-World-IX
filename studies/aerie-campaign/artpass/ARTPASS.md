# Making one Highgale Heights room's art pass

For an agent given one room. Done means: the room's art scene written, rendered and painted over, its layers cut and
placed, the room redeployed to its id and walked in the game with every check passing, the frames read against the
brief, and the work committed on the current branch. Paths are from the repo root.

An art pass replaces the picture and nothing else. The floor, the camera, the doors, the people and the look-at
spots were walked in the game at the blockout and stay exactly where they are.

## Read first

- **`studies/aerie-campaign/brief/STYLE.md`**, all of it, then **`brief/<key>.md`**, your room. They decide the look.
  Where they and the blockout scene disagree about how something looks, the brief wins.
- Your room's blockout: `blockout/plans/<key>.py` (the floor, the front pieces and their indices, the people, the
  markers) and `blockout/scenes/<key>.py` (the land, the sizes, the light). Its picture: `out/<key>/flat_blockout.png`
  and `overlay.png`. Its walk frames: the newest `.harness-runs/*-walk_room/shots/<key>-*.png`.
- **`studies/aerie-campaign/artpass/kit.py`**: this campaign's shared builders and its palette as data. Read what the
  rooms before you put there and use it. Add what a later room will also need.
- Black Lantern Village's art pass, which this one is made the same way as:
  `studies/village-cave-campaign/README.md`, *For the art pass*, *The art pass* (the table of what each tool and
  builder does) and *Depth-sliced front pieces*; its library `artpass/lib.py`; and two of its scenes as worked
  examples, the nearest to your room: `artpass/mouth.py` (a face of layered rock in daylight, `Strata`, `rock_block`,
  per-lamp light layers), `artpass/gate.py` (a palisade, a yard), `artpass/square.py` (a wide room, dressed stone),
  `artpass/inn.py` or `elder.py` (a cut-away interior, lamps), `artpass/hall.py` or `depths.py` (a cave).
- The skill `laying-out-ff9-fields` if you place anything a walker can touch.

## Steps

**1. The audit, on the blockout's render, first.**

    py studies/aerie-campaign/artpass/art.py occlusion --room <key> --tag blockout --inset 80

Read `out/<key>/occlusion_blockout.png`: red is anything drawn in the plate that stands between the camera and a
spot a walker can reach, so the game would draw the walker over it. Everything red must end as one of: a **front
piece** (below), moved off the line of sight, or made low. On the Cloister the audit flags every prayer-flag line and
the stall's awning: **anything strung or roofed in the air in front of floor is a front piece.**

**2. The scene**, `studies/aerie-campaign/artpass/<key>.py`, on the blockout's Stage. Start it as `art.py`'s
docstring shows (our rooms first, then `bl_block`, then `kit`). Copy the blockout scene's land (its height function,
its `S.ground` call with the same `deck=`/`margin=`, its cut-aways) and re-dress it; then build the brief's changes
in its order. Leave `blockout/scenes/<key>.py` as it is.
- **Front pieces keep their indices and their feet.** You may **add** pieces: a new `P.piece(<next index>, "<name>",
  <foot>)` in the plan, the foot being the ground spot that gives the piece its depth, then `py
  studies/aerie-campaign/blockout/run.py --room <key> --only wire`. Never renumber, never move the floor. Every front
  piece is cut into depth slices by default, so a tall or long one sorts correctly against a walker part by part.
- **Colours** from `kit.PAL`; **the sun** is `kit.SUN` (its height may change by up to 10 degrees, its compass
  direction never); **a person is 560**.
- **The red law.** No red but where the brief puts it.
- **The window.** The game shows 224 rows of the picture's 448, following the player. Put the detail where the
  window goes; keep what it never reaches plain.
- **Lamps and shafts.** A lamp that lights the picture: render with and without it (`--lamps 0`) and give
  `finish` the `--unlit` tag, as Cliff Hollow did. A shaft or a glow in the air: its own additive layer
  (`--glow-linear`), as the Windpipe's blockout drew its shafts. **No haze volume in the render that makes the cut**
  (it leaves holes in the front pieces): fake air with layers, or render the passes again without it (`--passes`).
- **Shared builders go in `kit.py`,** each with a docstring naming its arguments and the rooms that use it. Do not
  edit anything under `studies/village-cave-campaign/`: wrap or copy what needs changing.
- **A kit change must not change a finished room.** Add arguments whose defaults leave the old behaviour. When you
  have changed anything inside a builder, a material or a colour that a finished room uses, run, before you commit,
  `py studies/aerie-campaign/artpass/art.py kitcheck --room <key>` for each finished room (the rooms with a section
  under *The art pass* in the README). It renders that room twice at test quality on the CPU, with the kit as
  committed and with the kit as it stands, compares colour, piece index and depth bit for bit, and deletes both
  renders: about three minutes a room, and the room's art is not touched. `DIFFERENT` (exit 1) means that room's
  picture would change the next time it is rendered (its later-state rooms are rendered from the same scene): make
  the change an argument instead, or say in your report which room changes and why. It is a yes or a no, not a
  measure: one jar colour moved by two levels differed on nearly every pixel.

**3. Render.** One Blender at a time on this machine.

    py studies/aerie-campaign/artpass/art.py render --room <key> --spp 24 --res 50      # a test, about half a minute
    py studies/aerie-campaign/artpass/art.py render --room <key>                       # the final: 160 samples

It fails when the scene did not write a fresh render; the log is `out/<key>/blender_<tag>.log`. Tests are cheap, so
look often; at most **three final renders**, then go on with what you have and say what is weak.
After a test of a room with cliffs and shelves: `py studies/aerie-campaign/artpass/art.py seams --room <key> --tag test`
(0 pixels, or the land has a seam open: see what the Flag Stair found, below).

**4. The finish and the cut.** Since the seventh pass (Highgale README, *The finish and the weather*) all 14 rooms are finished
without brush strokes (`--look 2`, `look.py`) and their materials are aged (`weather.py`). A room's renders, finish options and
everything that has to be done again after a finish are one row of `final.py`:

    py studies/aerie-campaign/artpass/final.py --list
    py studies/aerie-campaign/artpass/final.py --room <key>                     (all of it; --only render, --only finish for half)
    py studies/aerie-campaign/artpass/final.py --room <key> --fix x0,y0,x1,y1   (one small place of the scene was changed, no light with it: only
                                                                                that window is rendered, in picture pixels, and laid into the rest)
    py studies/aerie-campaign/artpass/art.py finish --room <key> --tag test --look 2 --flat 1 <its options>     (a test: only out/<key>/flat_test.png)

64 samples do: the same scene at 64 and at 160 differs by 1.4 levels of 255 in the finished picture, and no eye finds where.

What follows is the finish before that, still there without `--look 2`; its warmth, exposure and value options mean the same in both.

    py studies/aerie-campaign/artpass/art.py finish --room <key> --warm 0.0 --warm-gain 1.2 --green-gain 0.95 --vignette 0.2
    py studies/aerie-campaign/artpass/art.py check  --room <key>

The options are the village finish's. Its defaults are a warm village grade that turns this cliff ochre: start from
the line above for an outdoor room, and from `--warm 0.0 --warm-gain 1.0 --green-gain 1.0` for a cave or an interior.
The grade pulls the picture onto the band of the room's mood rooms (`out/<key>/paint_brief/`, made already); `check`
prints where it landed. Read `out/<key>/flat_art.png` at full size against the brief before going on.

Found on the Cloister, the first room lit by `kit.sunlight`: add `--exposure 1.1 --haze 0 --soften 0.85`. The
finish's default exposure (2.4) is for a lamp-lit village and washes a sunlit cliff out; its haze is a green-teal
fog, not this air; the softer stroke edge brought the detail finer than a game pixel back inside the game's band.
`finish` may be run again on the same render as often as needed: only a 160-sample render counts as a final. With
the palette's pale stone the check keeps four marks that are the brief's own (warm lights, blue shadows, a low
strongest saturation, many warm hues): do not grade them away.

Found on the Drill Yard, the first Spur room (dry air, mood rooms a touch warm): `--warm 0.035 --warm-gain 1.45` in
place of the two values above. The Cloister's options left it grey (typical saturation 17.7, red minus blue in the
lights 6.4, both under its band); `--warm 0.07 --warm-gain 1.6` overshot. And three things about the light there
that the other outdoor rooms share:
- **The sun is in the west-south-west and the wind blows the way its light travels.** A subject that faces east or
  north shows the camera its shaded side, and a flag streaming downwind is edge-on to the sun. Turn a washing line or
  a flag line 25 degrees off east-west so its cloth faces the sun and the camera both; for a subject that cannot
  turn, raise the sun (up to 10 degrees) and see `kit.ground_bounce`.
- **A shelf on a stepped cliff is in the next tier's shadow** unless it is wider than that shadow (the tier's height
  over the tangent of the sun's height: a tier 570 high throws 460, or 340 with the sun raised 8 degrees). Narrower,
  it shows as one lit hairline along its lip.
- **A lamps pair costs two finals.** Test with `--tag test` so a test never overwrites a final. The plate is the
  lamps-out render; the lamps-on one gives only the light layers and the front pieces' cut, so a third final can
  replace the lamps-out render alone when what changed is paint away from the lamps and the front pieces.

**A room graded with `--warm` starts its materials with that value: `MATS = K.materials(warm=K.SPUR_WARM)`.**
`--warm` warms the picture's lights, and the Mist is among them. The Yard's first Mist came out of the Spur's grade
pink-grey (median `#beb2b8`, red the largest channel on nine pixels in ten) and read in the game as overcast or
snow; a test render of the same scene graded with `--warm 0` gave `#b6b5c5`, and `--warm-gain` made no difference.
`materials(warm=)` gives everything that glows in the air's colours (the Mist, its wisps, and the two colours rock
and far ground fade to) the opposite tint beforehand (`kit.unwarm`), so it comes out of the grade as the palette's:
the Yard's Mist now measures median `#c0bfcf`, lightest twentieth `#dddbed`, blue the largest channel on all of it,
under the same grade. The scene need know nothing else; a room that grades with another `--warm` gives that value
instead, and the two must change together (the Yard keeps it as a named value, `WARM`). The Bells' rooms grade with
`--warm 0` and call `K.materials()` as before: nothing is tinted, and the Cloister renders bit for bit the same with
this kit as with the one before it (on the renderer's CPU device, `--device CPU`, which repeats itself exactly; the
graphics card differs from itself by a few levels on a few dozen pixels from one run to the next, so compare kits
on the CPU). **Measure the Mist after any change of grade**, away from silhouettes: its median (between `#b1afbf`
and `#c9c6d8`), its lightest twentieth (no lighter than `#e9e6ee`), and which channel is the largest (blue).

And three things the same review found about rock seen from far off, each now an argument of the kit:
- **Vapour is for a spot, not for a row.** `kit.mist_foot` in a row along a face the camera looks along (a ring every
  1,500 for 40,000) stood in front of that face as one white bank, and where a sight line crossed more than four
  lumps it came out dark (the renderer follows eight transparent surfaces): a snowbank with dark creases. A far
  face needs none: `cliff(mist=kit.mist_fade(level, over=4200))` and `mist_sea(feet=)` leave no line at its foot.
- **A far face is four fifths the air's colour and more** (`cliff(far=)` from 0.8), keeps its beds as faint lines
  (`far_beds=1`), and has beds thick, level and little jointed (`st=kit.strata(band=(300, 760), warp=10, pinch=18,
  unjointed=0.85)`, `relief` small): at 15,000 a game pixel is 24 units, and seen end-on every wobble, joint and
  facet is a dab across the beds. Give it `step=100` so a parting is drawn about four game pixels high there.
- **A far pinnacle is rock, not a lozenge:** `pinnacle(ledges=0.65, crown=0.9, beds=0.7)` steps its taper at the beds,
  breaks its top into blocks and keeps the partings as lines. Two a room at most, unlike in size and distance.

Found on the Flag Stair, the first room of the path: the first whose land is many cliffs and shelves, and the first
that looks down at the Mist from above.
- **Look for seams after every change of the land.** `py studies/aerie-campaign/artpass/art.py seams --room <key>
  --tag test` counts the render's pixels that show no surface (exit 1 if there is one) and says where. A cliff is a
  sheet and a floor is another; where two meet a sight line passes between them, and the picture has a pale blue
  sliver there, a game pixel wide and plain to see. The Flag Stair's first renders had a dozen. What closed them:
  a floor **laps** the lip of the face below it (5 past it) and runs 100 and more under the foot of the face above
  it; two faces that meet at a corner **cross** (each line runs on past the other), or are one line round the
  corner; each face has its own random stream (`np.random.default_rng(seed + k)`), so changing one leaves the others
  where they were. `kit.cliff` draws each END of its line in by about a sixth of `corner` and lays the face in whole
  steps of 18 from the start, so the far end can stop 27 short: a face that must reach a wall runs on past it.
  `kit.plan_floor` builds a floor whose edge is exactly a plan polygon (the lip's own line).
- **A face's top edge is drawn in rows 18 high.** A shelf whose height changes along its lip makes a staircase
  there. Keep a lip level and let the beds on the shelf peel back from it.
- **Which way a flag line may run.** A line that runs east-west with its flags lifted 55 to 80 degrees is edge-on to
  a camera that looks north and 28 degrees down: its flags are seen only when they stream level or higher
  (`flag_line(swing=(82, 102))`). A line that runs north-south, or to the cliff behind, shows them lit at 55 to 80.
  A cord that streams downwind (`kit.flag_streamer`) carries its flags in the wind's own plane, edge-on to the sun:
  they are lifted round the cord toward the camera (`turn=`).
- **A line that has snapped must not read as a short tied one.** The Flag Stair's first streaming half ran level
  from its post and ended, from the camera, on a kerb's top: the review saw a line strung between the two. What
  says loose, each an argument of `kit.flag_streamer`: it climbs away from its tie (`wind` with an up part) and its
  far third snakes (`whip`); its end is bare and frayed (`bare`, `fray`), and falls in open air, not on, nor in
  line with, an edge of anything built (`kit.streamer_path` gives the cord without building it: project it with
  `out/<key>/cam.json` first, then measure the end in the render's piece-index pass); its flags are the palest and
  the most torn (`fade`, `ribbons`, `torn`). Three things the room decides:
  - **Who stands behind it in the picture.** A front piece is drawn over whoever stands behind it, and the Flag
    Stair's sentry is 220 picture pixels tall with his ears: flags across his face are a fault the audit cannot
    see. Measure the sprite in a walk's frame and leave the flags out there (`gone=`).
  - **Its shadows.** The sun stands in the wind here: a cord that runs with the wind from a post throws its shadows
    inside the post's own. Turn it 15 to 20 degrees off the wind and they fall apart from it.
  - **What it crosses.** A post that stands beside a flight in the picture gives every cord from it a first stretch
    across that flight: keep the far flags, the snake and the end for the ground beyond it.
- **The Mist from above.** A camera pitched down sees the Mist only where a sight line passes the land altogether:
  here the bottom-left corner, past the path's west end. Raise the Mist until it shows (the Flag Stair's is 1,100
  below its lowest floor: at 1,875 nine thousand pixels of the picture were Mist), size its puffs for the distance
  (300 and 135 at 6,000), and give `mist_sea(feet=)` a small radius (150): inside it the surface is plain.
  Measure it with `py studies/aerie-campaign/artpass/art.py mist --room <key> --below <a height just under
  mist_fade's z_mist>`. Two things it found:
  - **The grade can darken it.** In the vignette's corner of a picture that is mostly pale lit rock the kit's Mist
    came out `#918e9b`. Scale the sea and the colour the rock fades to TOGETHER, in the scene:
    `mist_sea(value=V)` and `MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * V)` (V 1.36 there: median
    `#b5b2c2`, lightest twentieth `#dad7ea` away from silhouettes). A `mist_climb` scaled the same way came out a
    white bank against it and was left out.
  - **Rock that fades with the sun on it goes white on the way** (lit rock plus the glow): snow. Take the face down
    to the shade first (`cliff(shade=(0, -420, 0.8))`) and let it fade only below that (`mist_fade(over=450)`).
- **`'paving'` warms what it is given.** The bare bed's colour (`kit.limestone_floor`) through `'paving'` came out
  of the grade ochre (`#e2ceaf` beside the path's `#e0cfba`); in `'rock'` it is mottled and a fifth darker. For a
  clean lit level: `kit.floor_colour` in `'paving'` with uv.x 0 (unpaved) and the bed's joints darkened into it.
- **A lamp in open shade** needs far more than one in a shed: 750 at 95 in front of the door's niche (the Yard's
  forge fire is 90). `finish --glow-gain` scales the light layer without a render: compose `art/plate.png` with
  `art/light_<name>.png` times a few gains and measure the lit stone (red minus blue above 0, nothing over 240)
  before choosing. There 0.9, with a pair from one paint; 0.6 lightened the gate front and left it blue. Two ways a
  pair differs by more than its lamp, both of which end up in the layer (read `art/light_<name>.png`):
  - **The third final replaces only the lamps-out plate.** The two renders then differ by whatever paint changed
    (there 19 levels on a fiftieth of one band). A fresh pair costs two finals.
  - **`kit.lamp_niche(lit=)` draws its flame from the random stream it is given only when lit**, so whatever the
    same builder draws after it from that stream comes out a little different in the two renders (there the tile
    cap's colours: 3 to 9 levels on a twentieth of the cap, 21 at most). Give the niche a stream of its own
    (`np.random.default_rng(seed)`). Found after the Flag Stair's finals were spent, and not mended there.
- **A face at the picture's edge that looks away from the sun** is lit by the sky alone and comes out of this grade
  near black, a hole more than a drop (the Flag Stair's path face where its lip turns north: `#2e354b`). One soft
  light in the Mist's colour, out over the drop and facing that stretch only (`S.area(name, pos, 600, colour=(0.84,
  0.86, 1.0), power=600, aim=...)` from 700 away, below the floor's level) brought it to `#5c5e74`, the tone of the
  painted shade under the other lip; the floor above and the sunlit face beside it took 1.00 and 1.07 of what they
  had. `kit.ground_bounce` is not for this: it reaches every face in the room that looks away from the sun.
- **`--clarity 0.6`** for a picture that is mostly one pale lit floor: at the default 0.85 the check marked the
  value step, the hard steps and the detail at one game pixel as busy; at 0.6 they are unmarked.

Found on the Lift Landing, the first room on the campaign's HIGH camera (pitch 48, looking north from 4,236 up): the
floor is most of the picture, and the Mist is looked down into and is a fifth of it.
- **What a camera pitched 48 down sees.** Tops. A floor, a roof, a ledge's top, a flag lying on the wind, a wheel's
  shadow: whole. A wall that looks south: at two thirds of its height. A wall that looks east or west, anywhere near
  the camera's own east position: edge-on, a line (the plan's winch house stands in the east cliff and faces west:
  13 degrees off its own plane, nothing). A cliff below the rim that runs north: none of its face, only the tops of
  its ledges, each lower one further out (`cliff(hang=True, benches=...)`), and past them the Mist.
  - **Height is depth.** A point `h` up is as near the camera as floor `1.11 h` further SOUTH (the tangent of the
    pitch), and is drawn where floor `0.8 h` (at the front) to `1.3 h` (at the back) further NORTH would be. So a
    gate front 1,000 up at the back wall sorts as floor 1,100 nearer: a lamp's layer takes its depth from its `foot`
    (`lights.json`), and unless that spot is nearer than the lit parts of a sliced front piece those slices cover
    the light. The Lift's gate lamp has its foot on the floor 1,330 south of the gate.
  - **Anything hung over floor** needs its foot well over a head: the Lift's banner hangs 840 up, 150 south of the
    wall, and the audit flags no spot under it. Lower, it is a front piece.
  - **Flags.** Lifted 55 to 80 degrees by the wind a flag lies near level, and from above that is its whole square
    whichever way its cord runs (on the Flag Stair's low camera a cord across the picture shows them edge-on). A
    line can run out over the floor far over every head: the Lift's longest goes from the gate's finial to the east
    cliff, 1,180 to 1,310 up.
  - **The audit on a TEST render** reads the `pieces.json` of the last full-size `finish`. Before the first final
    that is the blockout's, with every piece one layer at its foot, so the wheel's own rim is flagged in front of
    whoever stands beside it (15 spots here). Only the audit on the final says what the game will draw.
- **The floor seen from above.**
  - `'paving'`'s own flags are small and even: from above, a tiled yard. `kit.flagstones` gives the monks' big uneven
    ones as a colour, a joint depth, each flag's tilt and where water lies, for `'paving'` with uv.x 0 on a
    `plan_floor` 12.5 apart (`z + rise - 9 * groove`: the sun then draws every joint).
  - **A paving that stops along a ruled line reads as drawn.** The walkable floor's edge is straight; the flags end
    in steps past it, against bare rock a flag's thickness lower.
  - **A puddle: its edge is the water's own outline, its tone varies, and it is lit as the stone is.** Three were
    wrong first. In `'water'` (deep still water, dark) it was a slab of blue slate on the pale flags. Then
    `kit.mat_puddle` only glowed, one flat colour as bright in the wheel's shadow as out of it (`#a3b4d0`, the sky,
    was a swimming pool; `#a4abc4` a paler slab), on a sheet that kept whole cells of a grid 8 apart: the review
    took those down as flat slate patches with stair-stepped edges. THE GAME SHOWS THE PLATE AT NEARLY ITS OWN
    SIZE (384 game pixels across 1,234 screen pixels, and the plate is four to one): a step of two picture pixels
    is seen. What a puddle needs:
    - **The edge.** `kit.pool_sheet` lays its sheet on a grid 6 apart and moves every vertex just outside the water
      onto the pool field's half level, one step down the field's own slope. So the field must be smooth, rise
      inward and not be clipped above its half level (`flagstones`' grows by 1 for every 12 in).
    - **No limit may bite.** The first sheet was masked to the floor's outline, off the store's step and clear of the
      wheel's bed stone. A mask brings the staircase back; the same limit as a field is smooth but still cuts the
      water along its own line, a straight run. Lay puddles in flags that are whole and that nothing stands on:
      `flagstones(dry=[points], sunk=[points])` says which flags have and have not sunk (the bollard stood in the
      middle of the biggest puddle: the puddle moved to the next flag, not the bollard).
    - **The outline's shape.** A sunk flag's own rectangle drawn in, its corners rounded, less a slow wander
      (`puddle=(inset, wander, across)`). Map it before rendering (evaluate the field on a grid, no render): with a
      wander of 110 across 170 the big one was a rounded rectangle with two straight sides, with 140 across 150 a
      branching amoeba, with 170 across 170 a blob with a tail. A long narrow flag holds a strip with straight
      sides whatever the wander: sink a squarer one.
    - **The tone.** `shallow` at the edge (`#858b9b`) to `deep` (`#5f6a86`) from 40 in, and a pale glint 9 wide along
      the edge that lies TOWARD THE SUN only. A pale rim all round (the first shallow colour, `#9aa2b8`) is an
      outline drawn in white.
    - **The light.** `mat_puddle` is the sheet's colour lit as the stone is, a fifth of it a mirror: in the wheel's
      shadow a puddle is a dark blue patch, in the sun slate blue with a white edge. Keep the damp margin (the
      whole sunk flag wet-dark): it is what says the water lies IN something.
    - **It moves the Mist.** The glowing puddles were among the picture's lights. Without them the grade set the
      same sea five levels lower, onto the band's edge: measure the Mist again after any change to the floor.
  - **The shadow is the subject's size.** The wheel is 610 across and stands on edge: from above it is a thin
    ellipse and its shadow is the larger thing. The sun 9 degrees lower (`sunlight(lift=-9)`, of the 10 a room may)
    made that shadow a third longer.
  - **Pale rope in bulk grades yellow.** The palette's rope colour is right for a cord; a coil, a drum of it, a
    wicker basket came out of the Bells' grade golden, louder than the saffron flags. `kit.PALE_ROPE` and
    `kit.WICKER` have most of the yellow out.
  - **Cushion plants on pale lit rock read as limes**, and a ledge with one every 190 as a row of dots. A third as
    many, greyer (`cushions(colours=)`).
- **The Mist as the main subject.**
  - **Its value is steep, and the rest of the picture moves it.** Here the Mist is a fifth of the picture and the
    grade's tone match counts it among the lights: `mist_sea(value=)` 1.0 gave a median of `#b8b6c7` away from
    silhouettes, 1.1 gave `#dddaed`, and at one value a white banner hung in the sun elsewhere in the picture took
    it up six levels. The Lift's was 0.965, set on the last test and measured again on the final; in the
    follow-up, with the puddles no longer glowing, the same sea measured `#b2afc0`, 0.975 gave back a level and a
    half, and it is 0.99 (`#b8b5c7`). Scale
    the colour rock fades to with it (the Flag Stair's note) and **everything of vapour**: `mist_wisps` and
    `mist_climb` take a `colour`; in the kit's own, against a scaled sea, the first wisps here were grey streaks.
  - **Vapour in front of the cliff takes the cliff away.** Six thin wisps and a `mist_climb` under the jetty were a
    white bank with flat faces where the brief's strata should be. Two wisps 90 to 140 across are enough to say
    Mist is drifting past.
  - **A tower of vapour near the camera has no surface.** `mist_sea(towers=)` is right at 10,000 and more; at 6,000
    it is the sea's own colour on the sea and cannot be seen. Four things were built here before one read as vapour:
    - *Round heads of cloud in the Mist's opaque material, piled, their form painted* (`crease` 0.42, `form` 0.85,
      on a mound in the sea): the first pass's. The review took it down as A HEAP OF SNOWBALLS: each lump a closed
      round outline sitting on the next, a dark crease under each (27 to 50 levels under its surroundings at game
      size). STYLE.md's law is a cloud sea, never snow.
    - *One heaving opaque column, billows of three sizes painted on it, creases a tenth of the way to `mist_deep`*:
      a glacier. Its creases were thin lines on a smooth pale sheet and it had an edge. And it stood where the
      first did, 1,300 below the deck: its lower two thirds were under the picture's bottom edge, so it was a pale
      wall coming in from the corner and its foot was never seen. PROJECT THE AXIS FIRST: on this camera 1,700 of
      height at that distance is 80 game pixels.
    - *Lumps of the edge-less material (`'mist_wisp'`), painted, with the lee of each at the sea's own colour*:
      vapour at last, but each billow's lee was a crease 36 levels under the tower's median.
    - *The same with plain lumps round the axis to close the gaps*: they stand in front of the billows and hide
      them; a faint smear.

    `kit.mist_tower` as it is: eight big lumps up a leaning, bowed axis, fourteen middling ones on their sides,
    sixteen small on those (on the side the camera sees), four plain ones BEHIND the column as its soft body, three
    long ones drawn off the head downwind, three of the sea's own colour round the foot. What made it read:
    - **No outline anywhere**, so no two billows meet in a line. A lump's grid poles go at its ENDS: on top, where
      this camera looks, each was a pinhole (the material is clear where the normal turns from the camera, and a
      pole's normals are poor).
    - **The whole of it in the picture**, foot and all, and the foot in the sea's own colour: no mound under it (a
      mound's lee is shaded: a dark band beside the tower), no ring.
    - **A lean the eye can see**: 22 degrees with the wind, the head drawn off downwind in three wisps.
    - **Tones close together**: `body` 0.15, `crest` 0.3, `lee` 0.03 less than body, each billow's crest a little
      more or less. Its creases are then 13 levels at the deepest (a game pixel against the median of the 9 by 9
      round it), one pixel in a hundred deeper than 8. The price: its billows are quiet, a soft plume whose form is
      its outline and its lighter sunward flank.
    - **Its lightest twentieth is `#e7e4f4`**, the band's top less a level and a half of luminance: `crest` 0.3 at
      `MIST_VALUE` 0.99 is as light as it may be.

    Around it: a sight line crosses many lumps and the renderer follows eight clear surfaces by default (past that
    the line comes out dark), so the scene sets `scene.cycles.transparent_max_bounces` to 32. The depth pass sees a
    lump where it is at least half opaque: `art.py mist --below` leaves the tower's body out of the sea's numbers,
    and the tower's own are measured against the same scene without it (the Lift's scene takes `--tower 0`): its
    pixels are where the one render stands above the swells and the other shows the sea. Measure its creases, not
    only its colour: the first pass measured the tower's colour, found it inside the band and said so, and the
    fault was its shape.
  - **The vignette greys a Mist that lies at the picture's edge, and `art.py mist` over all of it does not say so.**
    With the Cloister's `--vignette 0.2` the Lift's Mist measured `#bab7c9` over all of it and `#bebbcd` away from
    silhouettes, inside the band, and in the game's frame from the gate `#adaaba`, under it: the game shows the Mist
    in the picture's left 60 game pixels, and there the plate went from `#c4c0d2` by the cliff to `#9b98a6` at the
    edge and `#888692` in the top corner. The vignette takes 6 in a hundred at the edge; the tone match after it is
    steep where the Mist's values lie and made that 20. With `--vignette 0.0` (a `finish` again, no render) the same
    strip is `#b9b7c8` to `#c2bfd1` and the frame from the gate `#bbb8ca`; the picture's middle is a tenth darker
    for it (the lit flags `#f8e7d2`, near white, became `#ddcebb`, beside the Cloister's `#dacec4`) and red minus
    blue in the lights went from 6.5 to 2.3. **Measure the Mist where the game shows it**, in a walk's frame, before
    the room is called done.
  - **A follow-up that leaves the lamp's surroundings alone costs one final, not a pair.** `finish --unlit` takes the
    plate from the lamps-out render, the lamp's light from the difference of the two inside the lamp's reach, and
    the front pieces' cut from the lamps-on render's index and depth. So a new lamps-out render with the OLD
    lamps-on one is enough when nothing changed inside the lamp's reach or on a front piece's outline, and when the
    rest of the scene is THE SAME GEOMETRY: every builder here draws from a random stream, so whatever is rebuilt
    takes a stream of its own and the old thing's draws are still made, into nothing (`_first_tower_draws`, the
    bollard's first rope end). Check it, do not assume it: the two lamps-out renders' depth differed only where
    things were changed (nine places), the new render's piece index differed from the lamps-on one's on 4 pixels
    (a front piece's foot on a flag that is no longer sunk), the lamp's layer came out the old one to within 3
    levels and every front layer kept its mask. What it costs: `render_art.npz` is the old scene, so every tool
    that reads its depth with `--tag art` sees the old tower and the old puddles (copy `flat_art.png` to
    `flat_unlit.png` and give `art.py mist` `--tag unlit`).
  - **A pinnacle from above** shows its top and one side, and `crown=0.9` read as a chess rook: 0.6, six sides, a
    taper of 0.3. The nearer one more solid (`far` 0.5 and 0.85), each with open Mist all round it and neither behind
    anything built (the first stood behind the gantry's jib in the picture).
  - **The cliff under the rim**: shade first, then the fade, and the fade long (`mist_fade(over=2300)`: rock to 1,250
    below the rim, the Mist's colour from 3,560). `mist_sea(feet=)` along the cliff's foot, one every 420.
- **A cloth flat on a wall that looks south is grey.** The sun rakes along such a wall (a third of its light), and a
  bleached banner on it came out the colour of the rock's shade. Turned to the south-west on a pole that stands out
  of the wall it takes the sun square on, this camera sees it at seven tenths of its width, and its shadow lies
  along the wall. The wall leans back, so the pole is long: the cloth must hang clear of the rock at its FOOT.
- **Where a house can stand on a floor that is fixed.** The plan's hole for the wheel is a disc 300 across in the
  middle of walkable floor: a shed that fits it is a sentry box, and it would stand in the wheel's shadow. A bay cut
  into the back wall (`kit.rock_bay`, with `cliff(keep=)` leaving the opening free) is beyond the floor's edge,
  square to this camera, and shows what is inside it up to `height - 1.1 * depth`.
- **What the tests cost.** Ten test renders (one of them lamps-out, to see that the pair differs by the lamp alone),
  10 to 40 seconds each: four went on the vapour, three on the banner, two on the puddles and the rope's colour. Two finals (the lamps pair); the third was not needed. Give `kit.lamp_niche` a
  stream of its own (the Flag Stair's note): the pair's piece index is then the same on every pixel, and its depth
  differs on the flame alone.

Found on the Bell Loft, the first INTERIOR (seen cut away, on the pitch-27 camera) and the first room that looks out
through openings at things miles off. The Rain Hall and the Captain's Quarters start here.
- **THE GAME'S WINDOW: ASK WHICH ROWS IT SHOWS BEFORE THE PICTURE IS COMPOSED.** (The arithmetic below is a command now:
  `art.py window --room <key>`; see *Found on the Long Ledge*.) The game shows a window 398 game
  pixels wide and 224 high on the room's canvas. **It is centred on the walker's AIM POINT: his feet raised 324
  units, as the room's camera projects that point** (`FieldMap.charAimHeight`: 324 unless an event sets it with
  `SetCameraFollowHeight`, opcode 0x72). Its top row is `(the aim point's row) - 112`, and it stops at the canvas's
  edges. Measured by matching walk frames to the plates and projecting the walker's reported place and floor height
  with each room's `cam.json`: top row to aim row is 112.0 to 112.4 in the Bell Loft (15 frames, pitch 27,
  `.harness-runs/20261210-030249-walk_room`), 111.9 to 112.4 on the Lift Landing (14 frames, pitch 48,
  `.harness-runs/20261209-225827-walk_room`) and 111.9 to 112.5 in the Cloister (21 frames clear of the canvas's
  top and bottom, pitch 28, `.harness-runs/20261209-130256-walk_room`).
  **There is no fixed number of rows above the feet.** 324 units is more rows the nearer the walker is to the
  camera and the flatter the camera looks. Top row to feet row: the Bell Loft 153 at its back wall to 170 at its
  front (its first pass called this "155", which it is only at the back wall); the Lift Landing 134 to 136; the
  Cloister 147 to 152.
  **At the canvas's edges the window stops and the walker leaves its middle.** The top row is never under 0: on the
  Cloister's top terrace (three frames whose aim rows are 75, 81 and 106) the game shows rows 0 to 223. It is never
  over `canvas height - 224`: at the Cloister's front kerb (three frames, aim rows 339 to 343) it shows rows 224 to
  447. Sideways the same: on a canvas wider than the window the left column is `(the aim point's column) - 199`,
  held between 0 and `canvas width - 398` (the Cloister: 0 to 370; its 12 frames clear of both sides measure 198.9
  to 199.4). A canvas 384 wide is narrower than the window and sits in its middle, with 7 pixels of nothing on each
  side.
  So the highest row the game can ever show is the window's top for a walker at the floor's back edge, and from a
  given standing place it is `project(his feet raised 324) - 112`; rows above that are painted for nobody. In the
  Bell Loft rows 0 to 23 are never shown (the arches' crowns, the keystones, the tie beam) and from the telescope's
  zone the top is row 38 to 47. The first pass drew the view's subject, the Signal Tower, in rows 28 to 46, where
  far things fall on a camera pitched 27 degrees down, and the game cut it at the telescope; the follow-up moved it
  to rows 63 to 85 (18 rows of Mist over it in the telescope's frame). Before placing anything that must be SEEN:
  project the aim points of the places the player will look from and keep the subject 10 rows and more under the
  window's top. A far thing comes down the canvas only by coming nearer or standing lower (the sight line's slope
  is its drop over its distance). If the story wants it further or higher, the event that looks at it must move
  the window: a camera pan, or `SetCameraFollowHeight`.
- **Walk the lamps pair in the game BEFORE the third final is spent.** The Bell Loft spent it on a seam and a rug,
  then walked, and the frames showed the fault above. The game's frames are where a composition is judged; the
  third final is for what they show.
- **Build the room as a shell the light cannot leak into, and light it only where it would be lit.**
  `kit.arcade_wall` is a skin with real reveals through the wall's thickness; a lid, the sawn-away front wall and
  an awning over the sawn section are built for the light alone (`S.mb("vc", 0, camera=False)`, plain quads: the
  scene's `build_shell`). Then the sun, and `kit.arch_light` at each opening for the sky (260 to 330 for an opening
  400 by 850, with `kit.sunlight`'s own sky left on: the arch lights are what the room's level was set by), and one
  weak cool light the size of the missing front wall, inside it (260), so the near half is soft shade and not
  black. Close EVERY way round the shell: the first test had the sun on the lowest treads, in under the west wall
  where the stair goes on down past the picture's edge.
- **Work out where the sun lands before the brief's light is promised.** The sun travels east-north-east in every
  room, so it comes in at openings that look WEST or SOUTH and at no others. Its light falls `h / tan(elevation)`
  from an opening's edge `h` up (1.15 h with the sun lowered its 10 degrees), a wall's thickness narrows the beam
  by `thickness x (the travel's north part / its east part)` (163 of 380 here) and cuts its top by `0.99 x
  thickness`, and whatever hangs in the room takes its share (the bell's shadow took the far end of one beam, the
  curb caught the middle of it). The Bell Loft's brief asked for three patches through arches that look north: it
  has two small ones from the west, and says so.
- **The value match and a bright view.** The match is one curve through the picture's own value percentiles; it
  gives the brightest tenth of ANY picture the band's light value and up (74 at its middle) and the brightest
  fiftieth 92. An outdoor room's sunlit ground fills those and the Mist ranks under it. In an interior the view IS
  the brightest fifteenth, and at the outdoor rooms' `MIST_VALUE` the Mist came out `#dcd9ed`, off the top of its
  band. What brought it in, together: (1) **`MIST_VALUE` 0.38**, so that the surfaces the sun and the open sky
  stand on (the west arches' reveals and sills, the curb's lit top: 2.7 in a hundred of the picture) outrank the
  whole Mist and take the top fiftieth, and the Mist sits between the light value and the brightest; (2)
  **`--value-pos 0.5,0.5,0.5,0.5,0.5,0,0.1`**, which pulls those two values to the dark edge of the band. Before
  tuning, look at the lamps-OUT test's own numbers (the plate is that render): where the 90th and 98th percentiles
  of its toned luminance fall, and what share of the room is lighter than the view's lightest twentieth. Under 2
  in a hundred, no `MIST_VALUE` works: the 98th percentile is then inside the Mist and its top is pulled to 87.
  `% of picture above value 80` stays marked low: it is the Mist's band.
- **A view through an arch is arithmetic.** From the camera, a sight line through an opening lies between the
  slope over its outer sill and the slope under its inner crown (here 0.317 and 0.135 down per unit out), and
  between the bearings of its jambs as the wall's thickness narrows them. Below the horizon the further thing
  stands HIGHER in the opening, and a thing `D` out shows only between two heights; a far rock's foot can only be
  seen entering the Mist beyond where the sill's line meets the Mist. Write the three steps' distances and tops
  from that, not by eye. `kit.far_headland` is one step (give each an upper tier on its BACK, not in its middle:
  concentric tiers are a cake); `far` 0.56, 0.66, 0.75, 0.8 read as stepping away.
- **A thing 48,000 out is 74 units to the game pixel.** `kit.signal_tower` at that distance draws nothing: its legs
  are 50 across. `kit.far_signal_tower` doubles every member and drops what cannot read. Its pennant GLOWS
  (`'pane'`, the Mist's own light times `red`): the wind blows the way the shadows point, so a lit flag is edge-on
  to the sun. At `red` 1 the grade took it to pure `#ff0000`: lower it for the next one, and look. `kit.smoke` scaled by
  `MIST_VALUE` is the Mist's colour and cannot be seen: give smoke its own, darker or lighter than the Mist behind
  it by ten levels.
- **A full-size test render and `finish`** cut the room's art (the plate and every piece), not a flat picture only:
  that is what the audit on a test then reads (`pieces.json`), and it is overwritten by the final's. Half-size
  tests (9 seconds here) write the flat picture alone.
- **Run `seams` on the LAST test before the finals, at full size.** A course of `A.stone_ring` has real joints 5
  wide: down the well's shaft, between two things that hung in front of it, the camera saw out through one. It
  showed only after the clapper was moved, and `seams` had last been run before that. Anything built of separate
  stones that the camera looks INTO (a shaft, a niche, a cistern) wants a dark sheet behind it.
- **The third final can be the lamps-out render alone** (the Lift Landing's note). To keep the lamps-on render
  usable, nothing inside a lamp's reach may change: the mend here lifted the rug, which the candle's reach (520)
  touched, so the reach was drawn in to 330 in the same scene (`lights.json` is written by the last render).
- **`--glow-gain` by what is over 240, and where.** Measure the plate plus each layer inside its box: at 1.0 the
  pale wall behind the candle went over 240 as far as 20 game pixels from the flame; at 0.9 only the flames, the
  wax, the dish and the niche's sill do.
- **Smaller things.** A cloak hung by the middle of its hood and widening evenly is a hooded figure against the
  wall: `cloak_on_peg` hangs it by a corner. A rug needs 4 over the boards (`rug(z=floor + 4)`): they cup. Boards
  a shade warm (`#8d8a84`) come out of the cool grade brown; `GREY_BOARDS` is what stays grey. Burmecian stone in
  the sawn section under a cool fill is periwinkle: the section is monks' stone under a warm fill, at half value.
  A floor with a straight-edged well is two `board_floor` rectangles, not one with a hole (a hole's edge is cut in
  steps). On this camera a wall that looks east or west is a sliver: nothing hung flat on it reads; hang it on
  the back wall or stand it out.
- **What it cost**: twelve test renders (four at half size) and all three finals; four of the tests went on the
  Mist's value, three on the far steps' shape.

Found on the Bell Loft's follow-up (the tower moved into the game's window; the cliffs, the Mist, the sun and the
tally mended):
- **Far cliffs are height fields, not blocks** (`kit.far_crags`). A level-topped block on a rounded plan is a tree
  stump at 30 game pixels. Give it a plan outline broken by noise at three sizes, gullies, a wall that leans back
  and an uneven top; `flat=` holds a pad level to stand something on. For steps of tone going away there are two
  knobs: `far`, how much of the rock gives way to the Mist's glow, and `air`, how much of that glow is the air's
  grey and not the Mist's own colour. Raise `far` and lower `air` with distance, tint the rock cool
  (`tone=(0.76, 0.8, 0.95)`: sunlit limestone at `far` 0.5 had blue not its largest channel on a quarter of the
  nearest step), then measure each step's median on the graded picture: they must march toward the Mist's.
- **A far Mist is a painted floor, not puffs** (`kit.far_mist`). Beyond 30,000 a puff is a crescent a game pixel
  high, and rows of them are dunes. One level sheet with the swells painted in, drawn out sideways and fainter
  with distance, paler with distance: the darkest twentieth back from the silhouettes came to 8 under the median
  (17 with puffs). Its price: the swells are quiet, and the paint's strokes in a flat field turn with the arch's
  outline.
- **A sun patch must show which opening threw it.** Beside a big thing whose shadow cuts it, with its arch out of
  sight, it reads as light coming out of the thing. To keep direct sun on an opening's own stones and out of the
  room, stand a screen that only the light sees OUTSIDE the wall, up-sun, cut to the rays that would pass the
  wall's inner face (the opening moved by the sun's travel across the wall's thickness): `build_shell`'s
  `--sunstop`. Outside the wall it leaves the arch's sky light alone.
- **Taking something bright out of a room moves the grade, and a second finish repaints the room.** The value match
  is fitted to the picture: without the sun's patches the room's lights rose 3 to 9 levels (its darks not at all)
  and the Mist wanted `MIST_VALUE` 0.29 for 0.38. The strokes are laid from the picture, so they are laid again:
  outside everything that was changed the new plate differs from the old by a median of 6 levels at a picture
  pixel, 4 at a game pixel and 2 over 4 by 4 game pixels. "Nothing else changes" can be held and checked for the
  SCENE (the two renders' piece index and depth, the front layers' masks: all identical here), not for the plate's
  pixels. To hold those, `finish` would have to be handed a first pass's curves and stroke plan (`develop(frozen=)`
  does it for a lamps pair; no option saves one).
- **A light layer wants a pair rendered from ONE scene, and anything redrawn inside a lamp's layer wants the pair
  again.** The first pass's candle layer carried 36 levels of "light" on the rug's end, which was the rug lifted 4
  between that pair's two renders. The follow-up's tally lies inside the candle's layer, so the old layer would
  have laid the candle's light along the old scratches. Lay `finish.light_masks` over what changed before a
  follow-up is promised on the lamps-out final alone.
- **Measure an accent's game pixels after the grade, on the last test before the finals.** A grey stone room is far
  under the typical saturation the grade matches to, so the grade scales saturation hard: `ALX_RED` came out at the
  gamut's edge (`#a10406` at the median, the palette's is `#b3262a`) at every strength, and mixing it a quarter or
  half way to grey while raising its strength made it hotter (`#f71317`). `--grey 0.68 --red 0.51` gave `#be363b
  #c42c2b #b82d32`. The pennant was measured at picture size in one test and by eye in the next; the finals went
  out with it wrong and the recipe was found three tests later.
- **A tally at game size**: a group of five must be 6 game pixels wide and 5 tall or its cross stroke is lost. Six
  groups at 64 by 60 units were smudges; four at 100 by 84 read (`kit.hand_tally`: each group its own lean, size
  and spacing, the lines wander).
- **A render's rows map onto ALL the canvas's rows**: a 1536 by 1920 render is the 384 by 448 canvas with pixels
  15/14 as tall as wide. A script that reads world places back from a render's depth must scale the rows, not crop
  them; one that cropped 64 found no Mist and took arch stone for a far crag.
- **What it cost**: ten test renders (six at half size) and two finals.

Found on the Rain Hall, the second interior (a closed hall, cut away; the first WET room, the first shaft of light,
ten lamps):
- **THE GAME'S WINDOW FIRST, AS A TABLE, AND WHAT HANGS ON A WALL MAY HANG LOWER.** Before composing: for each
  arrival, NPC and look-at zone, the rows the game shows (the rule above), and for each thing the brief ranks, its
  rows and the walker's place from which it is whole. The plan's markers stay; a drawn thing does not have to stand
  where the blockout's stood. The Rain Hall's wheel came down 390 and its trough 80, and the wheel is whole from all
  of its own look-at zone where the plan's would have been whole from nowhere. What no drawn thing can mend (here:
  the default arrival's window starts under everything on the walls) goes in the report's first lines.
- **`art.py dry --room <key> --scale 4 --npz`: the scene without Blender, in ten seconds** (`dryrun.py`: the scene's
  script with `bpy` mocked, every builder's real geometry, flat-lit from the room's camera with a z-buffer). It
  writes a render's file, so `seams`, `occlusion` and `shaft` read it (`--tag dry`), and it writes the scene's
  `lights.json` and `shafts.json`. Compose on it; it found four holes and notches, three buried carvings and two
  alcoves hidden behind posts before the first render. It knows nothing of light (what it stubs is in `dryrun.py`'s
  header).
- **`kit.arcade_wall` with openings of two widths**: the FIRST opening's half width sets the spring, so pass the
  crown as spring plus that half width; and it cuts any course that starts under an opening's crown back to the
  opening's width for the course's whole height, which leaves a notch over a low head. Courses of one height that
  land on the crown, and a plate over each head (the Rain Hall's `head_plate`).
- **What stands on the floor hides what is on the wall behind it, from this camera, by its whole height.** The
  shrine's posts stood exactly in front of the plan's outer back alcoves; a basket on a shelf hid the lamp behind
  it. Project the thing's top and the thing behind before placing either (`cam.json`: `ff9`'s vectors).
- **THE PAIR'S DEPTH MUST DIFFER ONCE PER FLAME.** A flame is only in the lamps-on scene, so the two renders' depth
  differs in one cluster a flame that the camera sees. Count the clusters on the full-size TEST pair: the Rain Hall
  had nine for ten lamps, found after its finals, and its third final went on the tenth. If a final must go on a
  moved lamp alone, the lamp's body arrives in its light layer (lit side only) and not in the plate: say so.
- **A shaft of light is a layer drawn from the render's depth** (`kit.shaft_spec` in the scene ->
  `out/<key>/shafts.json` -> `art.py shaft --room <key>`, after EVERY finish and before rewire; `finish` deletes
  the light layers and writes `light_layers.json` afresh). For each pixel it adds the lit air between the camera
  and the first surface. It costs no final to change. At 37 levels in its middle the Rain Hall's was faint in
  the game; at 65 (87 at most) it reads, soft, and the stone behind it keeps its joints; `edge` 11 for a side one
  can see, 26 was a smear.
- **WHERE THE ONE SUN CAN REACH.** Its compass direction is fixed: from an opening in a west wall the light lands
  0.545 as far north as it goes east, at this room's 41 degrees 0.998 down. Work out where the beam lands BEFORE the
  opening is placed; the Rain Hall's slot had to stand at the wall's south end, off its look-at zone, to end on the
  drips. An opening in a wall that is edge-on to the camera is three game pixels: show it in section where the
  cut-away saws through it.
- **ONE LAYER HAS ONE DEPTH; A FRONT PIECE IS SLICED BY DEPTH.** A light layer drawn over a tall front piece is
  hidden wherever the piece's slices are nearer than the layer's floor spot, and the flat picture, which has no
  depths, shows it whole. The Rain Hall's shaft vanished behind a post in the first walk. `shaft_spec(strips=)` cuts
  canvas columns out as a layer at another floor spot. Read the slices' z in `<room>.scene.toml`; on the Rain
  Hall's camera a layer's z is 0.2505 times the distance along the camera's forward axis, plus 541 (a floor spot
  100 further south is 22 nearer; a point 100 higher is 11 nearer): check yours against two layers' z. **Prove it in a walk's frame**: scale the frame to
  398 by 224, drop 7 columns each side, find the row offset that best matches the flat picture, and take frame
  minus `flat_art_noshaft.png` over the layer's pixels in bands of ten columns. It should equal the layer; it was 0
  over the post.
- **The sun in a closed room comes through one hole** (`kit.sun_screen`: a box only the light sees, with the hole),
  and a closed room needs a shell (a lid, walls where the sawn-away ones stood): a light outside it for the sawn
  rock leaked 0.008 onto the floor until its edge was drawn back.
- **SET A DIM ROOM'S LIGHTS BY NUMBERS.** Render each group of lights alone at half size (options that scale each
  group; lamps out), measure the linear luminance of a dozen regions (floor front, middle, back; each wall low and
  high; a post; the sawn rock), and solve the powers for the targets. Three lights make a hall whose walls go dark
  upward: a wide soft cone from under the lid (floor and the walls' feet), a light the size of the missing front
  wall's lower half, and a light the floor's size just over it shining UP (the front light alone lit the back
  wall's top as much as its foot). The light's colour makes a cool room, not the stone's.
- **THE LAMPS' LIGHT IS ADDED AS RENDERED; THE PLATE IS VALUE-MATCHED.** So a lamp's pool depends on what the plate
  is under it: on a light blue floor (`#79a7cf`) a pool of `#3b240f` is a paler blue-grey. Put the plate's lights
  lower in the band (`--value-pos`, the three upper numbers; the Rain Hall: 0.25, 0.2, 0.4) before raising the
  lamps: the pools turn warm and a shaft reads, and the flames stay under white.
- **A LAMP'S LIGHT NEVER STANDS AT ITS FLAME IN A NICHE.** The niche's stone, a hand away, takes a hundred times the
  floor's light: a white oven. Stand the light 70 to 95 out in the open; a lamp low on a post is a cone aimed down
  and out (as a point it lights the post from its foot up: the warm wash from below); and a flame at the kit's
  strength 6 whitens its own niche in a dim room: 2.2 here (the scene's own 'flame' material over the kit's).
- **JUDGE LAMPS ON A FULL-SIZE TEST PAIR** (`--spp 32 --res 100`, 24 seconds a render, then the whole finish). A
  half-size finish of a lamps pair shows the flames and no pools at all.
- **Wet stone**: `kit.mat_wet_stone` takes how wet each place is from the mesh and turns it into shine; damp on a
  wall is a tint (`kit.dampen`) plus long thin runs (`kit.wall_runs`), never round pads (ivy, or rubble). A wet
  FLOOR under a soft light from above still reads as a pale floor: the puddles carry the wet (`kit.still_pools`
  into the floor's own hollow, `kit.pebble_ring`), and `kit.shaft_mirror` puts the shaft in a puddle (render once
  with and once without and subtract: it reached one puddle of four and none of the flags).
- **Falling water in a still picture** (`kit.drip_line`): each column's drops at their own moment, a bead under
  each hole, a ring on the water under each (`kit.water_sheet`); a drop 5.5 across and 24 long with its trail is a
  streak a game pixel wide and three or four long, and at `mat_drop(glow=0.7)` it is the lightest thing in the
  room after the flames.
- **Chase a mark on the map, not in the paint.** `art.py check` marked flat 4-by-4 blocks (31 in a hundred). Counted
  by rows: 12 points were the sawn rock under the front edge and 6 the rows the game never shows; the room itself
  was 14 in a hundred flat. Softening and stroke jitter did not move it.
- **What it cost**: some 28 test renders (17 at half size), all three finals, six finishes, six walks. The finish,
  the shaft and the value placement cost no final: walk the game on the pair, mend what the walk finds without a
  render if it can be, and keep the third final for what only a render can do.

Found on the Long Ledge, the path's second room and THE TEST OF THE CLIFF (a wide scrolling room, four fifths of it
rock face, nothing under its shelf, no lamps; `artpass/ledge.py`; README, *The Long Ledge*):

- **THE WINDOW IS A COMMAND: run it before the scene exists.**
  `art.py window --room <key> --walk 14 [--at "name:x,n,up; ..."]` prints, for each arrival, event, marker, door and
  places along the floor (each at the plan's own floor height), which columns and rows of the canvas the game shows
  from there, then the rows shown from anywhere, and for each named world point where it is on the canvas and from
  which of those places it is 10 game pixels inside the window. Write the table into the README, and put every
  ranked thing of the brief through `--at` before it is built and again when it has moved. The Long Ledge: rows 69
  to 362 and no others, so its brief's "bottom of the picture must be Mist, far below" and "sky in the cleft's top"
  could not be met as written, and the picture was composed for what the window does show. (The probe's canvas
  places are at height 0: an arrival on a floor at 300 is 31 rows higher than the probe says.)
- **A lip shows 40 to 70 rows of what is under it, never a sea.** So a shelf "with nothing under it" is: the shelf's
  own bed standing proud (`kit.shelf_profile`), the face under it in the bed's shadow, and THE ROCK GONE INTO THE
  MIST'S COLOUR BY CANVAS ROW, not by height: `cliff(mist=)` fades by height, and a near lip and a wall 1,000 behind
  it must be gone by the same row of the picture. Build the hanging face into a batch of its own, write each
  vertex's uv from its canvas row (and its depth, and which fade colour), then add it to the scene's rock
  (`ledge.py: lower_face`, `fade_of`). Measure the Mist in the game's frames, at the frame's bottom, from each end
  of the room: the east end's window here ends 25 rows higher than the west's and wanted the fade 12 rows sooner.
- **RENDER ONCE WITH THE FILL OFF.** A soft fill light hid for four test renders that the sun did not reach the
  room's subject at all: the plank walk runs along a wall that looks away from the sun, and the cliff above it
  threw its shadow over the walk, the cleft and the bridge. Give the scene an option for each fill (`--fill 0`) and
  look at the render's own `rgb` (not the finish) with the sun alone, early. Then work the sun out on the plan: it
  travels east-north-east, a shadow reaches 0.8 of a thing's height along that way (1.07 with the sun lowered 8
  degrees), and a wall the rays leave at only 20 degrees still shades what stands within 0.37 of its height of its
  foot. The floor does not move: the land round it does (here the massif stands back on a terrace).
- **A big face of beds is not a wall of blocks.** `kit.gale_strata`: hairline joints in the beds (16 deep), master
  joints through three to eight beds with one side proud (the piers), one bed in five proud so it overhangs,
  flutes, rain stains, each bed its own grey, and the village's pillow taken out (`sheer`). With the village's
  joints (46 to 56 deep every 200 to 700) a face 2,500 high was a cyclopean wall. On a face the sun rakes, a pier
  proud by 48 throws a shadow 90 wide: a low wall of them was a row of dark doorways (`crack_step` 14 there).
- **`cloud_shadow` on a wall wants `edge=0.45`** and its place worked out on the wall: at the default 0.8 it is all
  gradient, its full part was above the window, and it read as darker beds. Prove it by the difference of a test
  render with and without it (`--cloud 0`).
- **WHITE SHOWS IN SHADE ONLY.** Bird lime on sunlit limestone is not seen; under a lip that looks away from the
  sun, or inside a cloud's shadow, it is the clearest small thing in the room.
- **THE GRADE TAKES A MID GREY DOWN.** "Old grey timber" at `#a39d93` was a dull dark deck that looked unlit;
  `kit.OLD_BOARD` is `#c2bdb2`. And a far or faded rock's facet that looks at the sun comes out white (the bay's
  pinnacle: build it into a batch of its own and scale its colours, 0.74 here).
- **JUDGE WOOD AND SMALL THINGS ON A FULL-SIZE TEST** (`--spp 48 --res 100`, 55 seconds, then the whole finish): a
  half-size finish smears a lit deck to grey and a post's shadow away. **That finish writes the plate and the front
  layers, so the room can be deployed and WALKED on a test before any final is spent.** The first walk here was on
  a test's plate and found two things no render shows: the player standing in front of the whole cairn at its
  look-at spot, and a walk spot the router would not go to.
- **A look-at spot in front of its thing, under a camera that looks north: the player covers the thing**, and the
  prompt over his head covers what stands above it. Draw the thing beside the zone's middle (the cairn, 118 east
  of its marker) or taller than the player and his prompt; the marker and the zone stay the plan's.
- **Nothing in the plate may stand above the deck beside the way**: a feather's tip 28 off the boards was flagged
  for the three spots behind it. Lay such things flat (4), and keep a bridge's anchor stubs off the walkable strip.
- **The walk's spots**: 120 clear of a door's zone in every direction (35 under its corner and the router did not
  move), and not inside an event's zone unless the event is the point (a zone can be nearly as wide as a shelf).
- **What it cost**: 15 test renders (11 at half size), four dry runs, all three finals, seven finishes, four
  walks. The second final went on the first walk's findings on final art and the third on one white facet: with no
  lamps a final is one render of a minute, and the walk after it three.

**5. The audit again, on your render.**

    py studies/aerie-campaign/artpass/art.py occlusion --room <key> --tag art --inset 80

No reachable spot flagged, or each one left explained in your report.

**6. Place the layers and build.**

    py studies/aerie-campaign/blockout/run.py --room <key> --only rewire,build,lint,probe

Lint clean; the probe's only warnings the ones the blockout already had.

**7. Deploy in place and walk.**

    py tools/deploy_field.py studies/aerie-campaign/HG_<NAME>/hg_<name>.field.toml --id <id> --name HG_<NAME>
    HG_ROOM=<key> py tools/play.py studies/aerie-campaign/blockout/walk_room.py

Add to the room's `SPOTS` in `blockout/walk_room.py` a spot just behind and one just in front of each front piece a
walker can get near (not within 100 of a door's zone and not in a gap under 200 wide: the harness's router will not
stop at the first and cannot get out of the second, though a person can). Every check the blockout's walk passed must pass again (arrivals, spots, heights, each event's
own message, the doors). The game is shared: if it refuses because one is running, wait and try again; never start a
second. Then **read the frames** (`.harness-runs/<run>/shots/`): feet on the painted floor; a walker behind a front
piece is covered and one before it is not; the room's subject is inside the window from where the player stands to
look at it; nothing the brief said to leave out.

**8. Record and commit.** Add a short section for the room under *The art pass* in `studies/aerie-campaign/README.md`
(make the heading if it is not there): the commands you ran, what changed from the blockout, what is weak. Keep the
blockout's picture as `out/<key>/flat_blockout.png`. Commit on the current branch: your scene, `kit.py`, the room's
art and `scene.toml`, the plan if you added pieces, `walk_room.py`, the README; a message like the earlier ones,
ending with the co-author line they carry for the model you are.

Found on the Offering Shrine, the path's third room and THE FIRST OF TWO ROOMS THAT SHARE ONE PLACE (a gorge drawn
from both sides; a lamp in open shade; `artpass/shrine.py`, `artpass/gorge.py`, the skeleton `artpass/watch.py`;
README, *The Offering Shrine*):

- **A place two rooms share is ONE MODULE, in one room's frame, drawn in either by a shift** (`gorge.py`: `Gorge(mb,
  view=)`, `_Shifted` wraps a batch and adds the shift in `.add`, so the same builder calls make it in both frames).
  Write the second room's SKELETON at once (the shared module alone from its camera) and run `art.py dry` and
  `art.py window` for it BEFORE the first room's first render: the dry run costs 25 seconds and shows whether the
  first room's things land where the second room's plan has them, and whether they are on its canvas at all.
- **TWO CANVASES 384 WIDE CANNOT BOTH SHOW THE OTHER SIDE OF A GAP TWO PERSONS WIDE.** The plans had the gorge 670
  across (a person is 560) because each plan put the other side inside its own canvas; the owner read the first test
  picture as a gap somebody could jump. Print the gap in persons from the scene (`gorge.gap()`) and judge it with a
  walker beside it in a game frame before a final is spent. Widening it moved the far side in ONE room's picture
  (350 east, 1,500 north: depth costs few columns, and the bridge then runs obliquely) and took the first room off
  the second room's canvas. Say which room keeps the view, and say it to the owner.
  THE OWNER'S ANSWER: EACH ROOM DRAWS THE OTHER SIDE DEEPER INTO ITS OWN PICTURE. The module takes its lay before it
  is imported (`os.environ["HG_GORGE_LAY"]`), the first room's is the default and must draw the same arrays as before
  (prove it with `art.py dry --npz` before and after), and the second room's is found by a scan of the window table
  on its own canvas (`art.py dry` and `art.py window` take `--range 768x448` for a canvas the room does not have
  yet): further north brings the other side more columns inside the window and higher on the canvas, so a thing on
  the far rim cannot be inside both a high floor's rows and a low floor's.
- **A lamp must be SEEN before it is counted**: the first test pair's depth did not differ anywhere, because a jar
  stood between the flame and the camera. Count the pair's depth clusters on the first full-size test pair, not on
  the last.
- **A lamp in open shade under a small roof: 40, not 90** (90 warmed the whole niche behind it); `--glow-gain 0.9`.
  Put it where the roof's own shadow falls and where nothing taller stands on the camera's side of it.
- **A MEND INSIDE A LAMP'S REACH OWES A PAIR; the plate is the lamps-out render.** When the budget has one final
  left, the final goes on the lamps-out render and the lamps-on render beside it can be a full-size test render:
  `finish --unlit` takes from it only the lamp's light inside its reach and the pieces' cut. Measure the difference
  first on the pair you have (a 48-sample lamps-on render against the 160-sample lamps-out one: 0.0026 in the mean
  here), look at `art/light_<name>.png`, and say in the report that it was done.
- **BEDS, NOT BLOCKS, AND IT TAKES TWO THINGS**: thin unequal beds (`band=(45, 210)`) AND no bed with joints of its
  own (`unjointed=1.0`), with a master joint to 1,700 of face (`cracks=0.6`). `unjointed=0.85` with beds to 340
  still drew three courses of great blocks in brick bond on the wall that fills the top of every frame, and it
  passed a half-size test: JUDGE A WALL'S BEDDING ON A FULL-SIZE TEST CUT TO THE GAME'S SIZE, in the rows the window
  shows, before a final.
- **A niche is an arch with leaning jambs** (`gale_strata(profile=)`): a rectangle is a doorway.
- **What the Mist must not do in a gorge**: a vapour tower or `kit.mist_climb`'s plume seen against the Mist's own
  floor is a white figure standing in the gorge. A wisp wants the dark wall behind it.
- **A GORGE IS NOT THE OPEN SEA: THE MIST HAS TWO COLOURS AND THE ROCK TWO FADES.** The path's long pale fade
  (`cliff(mist=)`, rock gone into the Mist's colour over 700 of height) is for rock standing in the OPEN sea. Between
  two walls it draws the lower half of both walls as Mist, the walls go paler downward and the gorge reads as a pale
  trench with a floor in it (the Shrine's first finals: 1,615 deep, it read as 900). Between the walls: rock down to
  25 to 250 above the Mist's surface (a noise along the wall, so the vapour laps it in banks and meets it on no
  level line), its own colour taken down to (0.40, 0.46, 0.70) with depth, and the Mist STYLE.md's gorge colour
  (the palette's deep Mist times 1.08 lands `#8e90ad` in the game's frame) with its puffs drawn stronger and mounds
  of it against both walls' feet: a level dark surface between two walls is a canal. The open Mist keeps its band.
  Measure the two apart, each in the flat picture and in a game frame. Build the mask on the walls' plan lines, and
  give a face its LIP's share of it, not each vertex's own (`gorge.py`: `in_gorge`, `_to_line`, `fade_of`, `deep_of`).
- **A hole the seams test cannot see**: a face torn between two cut-outs (a pier 3 wide) shows whatever lies behind
  the whole hill, and that was the Mist: a near-white sliver, 0 on `art.py seams`. Put rock behind a thin pier.
- **The cleft's black**: the box behind it at `#020203` and the walls darkened from 30 inside the mouth over 300; at
  `#15161a` the sky's fill made a saturated blue panel. Nothing lies inside it (two stones in a black opening are a
  face).
- **A saturated cloth against a black opening leaves a dark red fringe in the grade** (the picture's only saturated
  red, 2 game pixels): fly a rag against lit stone.
- **Two posts one behind the other from the camera are one post with two heads at one height**: 560 and 640. A carved
  head reads by its beak: 3.1 radii long, hooked, a tone darker than the head, in profile to the camera.
- **A thing hung from a bridge's end and a thing bolted under its middle stand in each other** from a camera that
  looks along the gorge: the pulley went on the prow's face beside the stub.
- **A hull plank's pink at full strength is the most saturated thing in a limestone room**: `plank_basket(pink=0.45)`;
  old iron takes `#6f6252`, since `RUST` grades to a red.
- **The walk's router and a neck**: a walker sent into a neck 100 wide between two cut discs could not be planned
  out of it and every later check failed from there, though a player walks in and out on held keys (a short probe:
  `g.walk("right", 45)`, then `"left"`). Keep the walk's stand points out of necks, and before calling
  a place a trap, probe it. The same router twice failed to enter a cleft for a door that walks 4 of 4 alone
  (`HG_ONLY=doors`): run the doors alone before reading a door's failure as the room's.
- **The kit's gorge builders** (each docstring has the arguments): `rope_lashing`, `cut_rope`, `carved_post`,
  `bridge_stub`, `hanging_walkway`, `pulley`, `capstan_winch`, `cable_roller`, `plank_basket`, `grain_sack`,
  `sealed_jar`, `roofed_shrine`, `old_court`.

Found on the Watch Steps, the path's sixth room and THE SECOND ROOM OF A SHARED PLACE (the Shrine's gorge from its
other side, on a wide canvas; no lamp; `artpass/watch.py`; README, *The Watch Steps*):

- **The second room of a shared module ADDS KEYWORDS and proves the first room's arrays** before its first change and
  after its last (`art.py dry --room <first> --scale 4 --npz`, three sha1s). Five keywords here, each defaulting to
  what was there; what only the second room sees (its own east part) it may redraw.
- **A front piece's head is height, and height is floor further north**: on the pitch-28 camera a point `h` up lies
  over a walker `d` north of its foot at his height `h - 0.53 d`. Work out who stands in a tall piece's COLUMN before
  its height is chosen: the mirror's glass on a 560 post lay across the face of whoever arrives from the next room,
  580 north of it; on an 800 post it clears his hair. The same for anything flying from the post.
- **A pennant that streams with the wind is edge-on to the sun** and comes out of the grade near black (`#51040d`).
  It glows: `kit.signal_mirror(glow=True, grey=0.35, red=2.4)` landed `#a72f32` for the palette's `#b3262a` on the
  first try under the path's grade. Measure it on a full-size TEST finish, not on a final.
- **Whitewash on a step is paint, not lumps**: flat strokes of unequal length along the nosing with gaps (`watch.py:
  nosing`), and where the camera sees a riser, the same on the riser. On a sunlit tread it shows little; on a riser
  or a cheek's face that the sun rakes it is the clearest small thing on the flight.
- **A cloud's shadow on a wall that looks south is placed ON THE WALL**: a wall point `z` up lies `0.385 (z - zc)`
  north of the ellipse's middle (the sun's shear), so the half-size north-south sets how far under the lip it is full
  and whether the floor above keeps the sun. Placed by its ground ellipse it missed the wall altogether; and a fill of
  2,600 from over the Mist lit the cliff more than the cloud shaded it (1,000). Prove both with a pair.
- **A flight cut INTO a landing hides the legs of whoever climbs it** (the landing's floor along the cutting's south
  edge is nearer the camera and higher): make that strip of floor a front piece (the same floor again, 2 higher, in
  the piece's pass, 8 past the cutting wall's top), and the wall's corner at the cutting's mouth with it.
- **The audit on a dry run reads the LAST FINISH's pieces**: a piece added or moved since is judged as plate. Only the
  audit on a full-size finish answers for a new piece.
- **The audit's last 2%** on a stepped flight is the tread's own top over a ramp walkmesh (up to half a rise at the
  tread's low end): nothing hides the walker, and no art mends it.
- **The walk's router and a pocket**: a stand point between a post's cut disc and the floor's edge (110 wide) held
  the walker twice, and every later check failed from there. Stand points go 150 clear of a cut on the open side.
- **`--clarity 0.85`** for a picture that is a fifth Mist: at the path's 0.6 the check marked five rows as smooth.

- **READ THE AUDIT'S OFFENDING PIXELS FROM THE RENDER, do not reason about them** (the Watch Steps' follow-up): the
  red pixels of `occlusion_<tag>.png` (1920 rows: scale rows by 1920/448, not by 4) against the render's `index` (0 =
  plate, else the piece) and `depth`. The first pass called its last spot "the tread's own top"; the pixels were the
  landing's floor beside the cutting.
- **A hole `seams` cannot see, again**: where a cliff's line ends against a flight's flank the line is drawn in and
  the gap shows whatever lies behind the hill (far air: a pale strip, 0 on `seams`). Put plain rock behind every
  such end. And a face whose line starts INSIDE a flight's footprint stands in the stair at its own top height:
  give that stretch the lower floor's height (`gorge.far_east(top=)`).
- **A stair seen side-on wants a going of 60 to 80**: at 128 a flight of seven read as slabs; twelve at 75 read as a
  stair (`rock_steps(steps=)`).
- **A fill over one corner is set on the raw render first**: two small area lights 600 from a lee at 1,500 and 500
  washed the whole landing white; 0.15 of that lifted the lee and left its shadow.

- **A MASK BUILT ON A POLYGON STEPS AT THE POLYGON'S OPEN SIDE.** `gorge.in_gorge` was 1 inside the two walls' polygon
  and fell with distance from the WALLS outside it: across the polygon's closing line, where there is no wall, it fell
  from 1 to 0 on the line, and the gorge's Mist met the open one on a saw-toothed edge (the sea's grid). Hidden in
  the Shrine's lay, across the whole view in the Watch Steps'. Blend across an open side by distance from that side,
  over 900, and measure the open Mist again where the game shows it (over 1,500 it left its band).

Found on the Windpipe, the first CAVE (camera 'cave', pitch 36; the roof cut away; three shafts and no lamp;
`artpass/windpipe.py`; README, *The Windpipe*):

- **A GAP WITH A BRIDGE IS TWO PERSONS WIDE IN THE PLAN, BEFORE THE ART PASS.** The blockout's crack was 400 across
  with a plank over it. Where both sides are walkable in one room the picture cannot widen it: the floor must, and
  with it the bridge, whatever stands at its end, and the look-at zone on the lip. Print every gap in persons when a
  plan is made.
- **A cave's roof is SAWN: end every face at the lid's height.** Faces that stood up past the lid stood in the open
  sun over it (the brightest things in the picture), and a wall between a slot and its target stood in the beam. With
  the faces and the land behind them ending at the lid (1,400 here), the picture's top rows are a dark cut.
- **Work out each slot from its target** (target less the sun's travel times the lid's height over the sun's fall),
  and ask whether it lies over the chamber: a slot over wall rock is a shaft from nowhere. Raising the sun its 10
  degrees and lowering the lid both bring a slot nearer its target. The lever moved across the room for this.
- **On a wall the light grazes, a slot's patch is a slanted bar**: here a slot 180 by 160 threw a bar 380 wide and
  900 tall across the bird. Aim it at the subject's head and body and let the rest lie in the room's own light.
- **A light the floor's size shining UP is what makes a dark wall readable** (the Rain Hall's): the frieze outside
  its shaft went from 0.008 to 0.022 linear with it, a third of the floor's level.
- **A carving that must be counted is a height field, not parts**: a grid 5 apart on the wall, each figure a polygon
  stamped in by its signed distance, grooves cut the same way, the colour darker where the relief's slope is steep.
  Nine bells 70 wide and 98 apart count at the game's size.
- **The 'rock' material reads uv as "gone into the Mist"**: anything lathed into it (drip-stone) glows white. Build
  such things into a batch of their own and add them again without uv.
- **A beam's strength is its thickness along the sight line**: `shaft_spec(gain=)` 0.085 for a beam 160 thick, 0.03
  to 0.04 for ones 200 to 240 thick, all near 50 levels. The kit's shaft colour is warm; daylight here is `#eef1ff`.
- **Two parallel beams one behind the other are one beam.** Part them across the picture.
- **Nothing floats over floor**: a small feather turning in a shaft hid 3 per cent of a walker behind it. Over the
  crack or against a wall only.
- **A crack seen from above shows only its far wall**, to a depth of 0.7 of its width: darken that wall by depth in
  its own batch, and put the vapour where the lowest sight lines end.
- **What it cost**: six dry runs, seven test renders (five at half size), one final, three walks on art.

Found on the Roost, the path's fifth room and WHERE THE RED LAW TURNS (a wide bowl under nesting cliffs; no lamp; no
kit change; `artpass/roost.py`; README, *The Roost*):

- **ASK THE SCENE WHO IS IN THE SUN, WITH A RAY.** `dryrun.build(key, [])` returns the scene's meshes without Blender:
  one ray from a point toward the sun against every triangle says LIT or which batch shades it and where (thirty
  lines, ten seconds). It found two things four renders would not have explained: a wall inside the rock standing in
  the rays 2,700 up-sun, and a shoulder cut to 1.15 of the distance under rays that climb 1.25, which still shaded what
  hung a hand lower than the point it was cut for (0.9 has room).
- **A cliff is a SHEET: the sun shines into the rock from above.** Give a tall buttress a dark lid (a quad only the
  light meets) and a passage its roof, or the hollow is lit through the opening.
- **To put the sun on one thing behind a wall that looks away from it, cut a NOTCH along the rays**: everything up-sun
  of the thing, in a band as wide as the thing, stays under the plane of its rays; the wall's own top edge shades the
  rest as before. Its floor may be steps; their risers look away from the camera but a sight line passes under each
  (a box behind each jump).
- **A bench steps a face BACK**: beside a face without one (over an opening) a sight line passes between them. No
  benches on a face that must meet another flush.
- **A sheer knee beside a doorway hides whoever is inside it**: that part of the face goes into the doorway's front
  piece (`cliff(keep=, piece=)` twice on one random stream: the two halves are one face).
- **WHITE UNDER A NEST: A WASH, NOT DRIBBLES.** `kit.bird_lime`'s dribbles, each tapering to a point, hung from a rim
  in a row are icicles in a game frame; so are runs of even width. What read as lime: the old stain first (bird_lime,
  grey, wide and long), then one curtain of columns side by side with no gap, each nearly as long as its neighbour
  (a ragged foot), white at the lip going grey down, a gap or two in it.
- **Red cloth that hangs on a south face glows** ('pane'): start from `red=1.0, grey=0.2` for a banner seen whole
  (the Watch Steps' 2.4 is for a pennant edge-on: here it was `#fd5256`).
- **The far sea with `far_mist`'s Long Ledge settings (haze `#b4c6d8`, pale 0.9) is a blue-green sea** when it is more
  than a notch's worth; with the kit's haze at value 0.93 it was white. `haze="#b9b7ca", pale=0.6, value=0.7` landed
  `#b1afc3`. A bank between walls takes the gorge's colour by distance from its open side.
- **Anything a nest's size hung over a rim that overhangs floor stands before a walker**: keep the rim behind the
  floor's back edge less the audit's inset.
- **What it cost**: three dry runs, two half-size and three full-size tests, one final, two walks.

- **LIME IS PAINT IN THE ROCK'S OWN VERTICES** (the Roost's follow-up): any strip laid on a face has a foot and an
  edge, and read as ice whatever its shape. Build the face into a batch of its own (`roost.py: held`), note where
  each nest sits, and blend white (over an older, wider grey stain) into the face's vertex colours before it joins the
  scene (`paint_lime`): no thickness, no edge, no foot. The palette's off-white is not seen on lit limestone: paint
  1.12 white on a stain of `#7d7973`.
- **A face's top edge is drawn in rows as high as its `step`**: along a lip that climbs (a ramp's outer edge) a step
  of 18 is a saw. Cut the lip where it starts to climb and give that face a step of 6.
- **A drop reads as deep when rock is rock nearly to the Mist** (the Shrine's rule, measured here): the foot 600
  lower, the bank 600 lower, `mist_fade(over=150)` for 320, and the hanging face's shade to 0.8.
- **A multiplier on the Mist's vertex colour does not move the graded colour by itself**: `GORGE_ADJ` (0.91, 0.91,
  0.87) on the bank moved its median from `#9c9fc7` to `#9c9fc4`. Measure the bank on a full-size test FINISH before
  the final, as the pennant's red.
- **THE GRADE ANSWERS THE WHOLE PICTURE: a change in one corner moves an accepted colour in another.** The
  follow-up darkened the front (the deeper drop) and its red came out a fifth lighter (`#cc2024` for `#ac1d20`), its
  shaded floor 11 levels lighter, with no option changed. Measure the accepted colours again on every full-size test
  finish, and write the render's and the finish's options in the wip commit's message.
- **`finish --tag test` CUTS INTO THE ROOM'S `art/`**: after every full-size test finish, `git checkout --
  studies/aerie-campaign/HG_<ROOM>/art` (a half-size one writes the flat picture only).
- **THIN BEDS WANT A HARD PROFILE AND A FINE MESH** (the second follow-up): `band=(45, 210)` alone gave stacked
  pillows in the sun, because the village's bed carries a fixed 42 to 80 of undercut, 18 of worn top and a swell of
  30 whatever its thickness, and because a face's rows are `step` apart and shaded smooth (at 18 a parting is a
  gradient 36 high). Take the three back out in a subclass of the kit's strata (`roost.py: HardBeds`: the same beds
  at the same heights, so nothing that sits on a bench moves) AND give the face `step=9`. The mesh did most of it.
- **What hides a pillar under a nest**: the nest's own rags first (send them over the rim the camera cannot see: the
  rim toward the camera is the pillar's front, the rim beside a banner is the banner's front), then a banner whose
  azimuth puts it inside the pillar's width (`radius x cos` against the pillar's half-width; widen a banner turned
  to the slant by one over the sine).
- **What the two follow-ups cost**: the first, unrecorded; the second, one half-size and three full-size tests, one
  final, one walk.

Found on the Spur Gate, the Spur's second room and THE FIRST THAT DRAWS ANOTHER ROOM WHOLE (the Drill Yard over its
wall; camera 'ext', 384 wide; no lamp; no kit change; `artpass/gate.py`; README, *The Spur Gate*):

- **ANOTHER ROOM OVER A WALL IS THAT ROOM'S PLAN THROUGH A SHIFTING BATCH** (`gate.py: Camp`, `cmb`): load the other
  room's plan (`RM.room("yard").plan()`), lay its frame on yours by a door (its way out on your passage's end), and call
  the kit's builders with ITS numbers and ITS random streams through a batch whose `add` moves every vertex and takes
  its colour toward the air's by distance (0.38 at the wall here: at 0.2 the camp was as strong as the wall). `kit.cliff`
  and the 'earth' material fade by `far=` and uv themselves: leave their colours alone. Another room's art scene cannot
  be imported (it renders at import): copy its builder calls.
- **PUT THE OTHER ROOM THROUGH `art.py window --at` BEFORE ANYTHING ELSE.** On a camera pitched 28 degrees down, what
  shows over a wall 700 high is the GROUND behind it from 2,150 on, seen from above; a thing 8,000 behind the wall is
  off the canvas's top (the Signal Tower's foot is row 27, its deck row -7), and no drawing brings it down but drawing
  it nearer than it is. Say which of a brief's far things the window cannot show, and build them plain where they stand.
- **A TIER ON THE FLOOR'S OWN LINE STANDS BEFORE THE WALKER** wherever the line runs toward the camera's side of the
  floor (here the nose of rock between a ramp's head and a forecourt's west corner: 46% of a walker, found by the audit
  on a dry run). The blockout's ground rose gently there; a `kit.cliff` does not. Take the tier 110 and more back from
  the floor and leave the strip bare low rock.
- **TO SHADE ONE THING, A RIDGE NO WIDER THAN ITS SHADOW, AND THE RAY SAYS HOW HIGH** (the Roost's ray, `dryrun.build`):
  a tier's top given as a function, high only up-sun of the thing. Lowering the sun 8 degrees took the shadow across the
  whole crest (at 51 degrees a ridge 1,000 over the floor covered its west half); 100 off the ridge left the top rim lit.
  The same ray says what a post's own shadow does: a rib standing 66 proud of a wall the sun rakes threw 120 of shadow
  on the planks east of it, and the wall was half posts' shadows; 43 proud, 77.
- **A WALL THAT LOOKS SOUTH IS LIT BY THE GROUND BEFORE IT**: the sun rakes it at a third. One soft warm light low before
  the wall, looking at it (`CourtBounce`, 550 over a forecourt 2,000 wide); at 1,100 the shade on the wall was gone.
  And the paint a quarter lighter than the kit's (the Yard's hull takes 1.3): the lit planks' lighter half then lands
  the palette's weathered red.
- **`kit.windbreak` READS AS A PICKET FENCE NEARER THAN 5,000** (upright reeds a game pixel wide, with gaps: the brief's
  own complaint about the blockout). A hurdle that reads as WOVEN at the game's size is level courses 17 high woven
  before and behind stakes 66 apart, each course starting on the other side, a sheet inside so nothing shows through,
  a ragged fringe on top (`gate.py: hurdle`); with the weave 7 deep and the courses 2 apart it was ladders of dashes.
- **A NAME ACROSS UPRIGHT PLANKS WANTS A BOARD OF ITS OWN**, proud of the posts (letters 86 high are 10 game pixels: a
  post, a shore or a bolt in front of one letter and the word is gone). Bolts above and below the letters, never among.
- **GLOWING RED, AGAIN**: a pennant edge-on to the sun under the Spur's grade: `red` 1.0 with `grey` 0.2 came out
  `#5f0c0d`, 2.4 with 0.35 `#e92d2d`, 1.8 with 0.35 `#ba2424`. A rim in shade ('pane'): 0.67 of the same colour.
- **THE CAMERA LOOKS UNDER A HANGING FACE'S HEM**: a face 1,700 deep round a corner the camera looks past showed the
  Mist's light under it, a white sliver, 0 on `seams`. A second face from just above the hem down to the Mist, drawn
  from 440 before the corner, with the SAME `shade` heights as the face over it (else it is a paler wedge).
- **THE MIST IN A CORNER TAKES THE VIGNETTE**: the kit's Mist came out of the Spur's grade `#a09fb4` in the game's frame
  where only the picture's bottom corner shows it. `mist_sea(value=)` alone moves the surface and not the rock gone
  into it: give `mat_limestone(mist=)` the same value (the scene's `MIST_VALUE`).
- **What it cost**: seven dry runs, one half-size and four full-size tests, three finals, three walks.

Found on the Captain's Quarters, the third interior and THE FIRST WHOSE LIGHT IS THE SUN THROUGH GLASS (camera 'int';
one lamp, the stove; five beams as layers; no kit change; `artpass/cabin.py`; README, *The Captain's Quarters*):

- **SUN THROUGH A SOUTH WINDOW GOES SIDEWAYS.** The one sun travels 0.55 north for 1.0 east: a patch lies mostly east
  of its window, as deep (north) as 0.55 of the window's height with the sun lowered its 10 degrees, less the wall's
  whole thickness. On a camera pitched 27 down a row is 9 units of deck: count the patch in ROWS before the brief's
  light is promised (here 20; the blockout's own sun gave 44). The east window's light lands on the east wall.
- **The light's shell may be thinner than the wall it stands for**, and its lid must stop at the glass: a wall 70
  thick left 7 rows of patch, and 260 of lid past the stern shaded the upper half of every window. Glazing bars 14
  to 16 wide and cracks 15 keep a dark line at 800 from the glass (the sun's edge is a sixtieth of the distance).
- **Ground the sun's own rays cross cannot be shaded by anything above it**: the rays that reach a window pass over
  the ground before it. A sheet the light alone sees, lower than the lowest sill, with a soft light under it.
- **A thing against the shell's outer side is in no light**: the door's leaf outside the east wall had to glow
  (`'pane'`), and a glow's colour is not lit, shaded or graded as paint is: measure it like a red.
- **ONE RANDOM STREAM, AND A THIRD FINAL ON THE PLATE ALONE.** Every `pick` after a changed builder moves when the
  change draws more or fewer numbers, and the front pieces are cut from the other render. Give what is new a stream
  of its own, burn the draws the old code made, and prove it: a dry run of the committed scene against a dry run of
  the new one must differ only where you meant (`render_dry.npz`: colour, index, depth).
- **Red ink on vellum in a brown room**: the palette's red times 1.62 mixed a third to grey came out `#ae1d26`;
  1.4 gave `#891216` and 2.0 `#d62a30`. A line 16 wide on a table is two game pixels; three routes are 109.
- **The kit's `'glass'` shines**: an unlit lantern's panes were the brightest cream in the frame. Darken the
  batch's colours in the scene (`MBS[("glass", 0)].C`) and give the scene a rough material under that name.
- **A sawn edge that climbs** in strips 40 wide is a row of dark blocks (each strip's top is the wall's thickness
  seen from above): fill each strip up to the next one's height in five.
- **What it cost**: six dry runs, two half-size and nine full-size test renders, three finals, two walks.

Found on the Signal Tower, the last room and THE ONE WITH ONE FRAME (camera 'low', pitch 6, looking east; no lamp; no
kit change; `artpass/tower.py`; README, *The Signal Tower*):

- **A ROOM CAN BE TURNED: turn the sun and the wind with it.** `kit.SUN`, `kit.WIND` and `kit.sunlight` are the
  story's frame (east, north). Where the plan's depth is the story's east, a story direction is the plan's (-north,
  east): call `S.sun` with the turned vector and give every builder its `wind`.
- **A Mist seen at 6 to 19 degrees is painted in the camera's frame** (`tower.py: build_sea`): a grid along the
  sight lines (one node to half a canvas row), the swells' noise on the canvas column and the logarithm of the
  distance. World-space cells are a wall of one swell near and hairlines far.
- **The Stage's camera sees 200,000 and no further**: a sky sheet at 300,000 rendered as the world's colour.
- **WHEN THE MIST IS MOST OF THE PICTURE, THE MATCH SENDS EVERYTHING ELSE DARK**, and a glowing red with it: its
  strength did nothing (1.8 and 2.4 both hex 872926). `--value-pos 0.5,0.85,0.9,0.5,0.5,0.5,0.5` lifted the land
  and the red together (hex a92b28); then more strength and less grey moved it (3.2 and 0.35: hex b53632).
- **Rows the game never shows still move the grade**: a dark sky in the unseen half took the picture's low ranks.
- **A proud bed with the face set back under it, on a face the sun is ON**, is a dark band with a pale strip
  under it: a lower ledge. A sunlit face wants beds that stand further out as they fall.
- **Braces in a wide bay lie nearly level**: a post up the middle of each face halves the panel and the X stands up.
- **A flare is a shaft seen end on** (`kit.shaft_spec` with the mouth a square about the mirror, `travels` toward
  the camera, `edge` its half width): soft, round, behind every walker, and changed without a render.
- **What it cost**: two dry runs, two half-size and six full-size tests, one final and a mirror-less render, three walks.

## Rules

- The floor is fixed. If the brief cannot be met without moving it, stop and say so.
- Do not change `blockout/rooms.py`, another room's files, the village's folder or any kit code under `ff9mapkit/`.
- Do not merge to master, push, or open anything outward-facing.
- The nightly test gate holds this machine from about 04:00 for an hour or two: if a render or the harness waits on
  it, wait.
- Report at the end: what you built; the check results with the run folder; the frames worth looking at; what is
  weak or unresolved; **what you added to `kit.py`, with each builder's arguments**, for the rooms after you; and
  anything you changed outside your room's files.
