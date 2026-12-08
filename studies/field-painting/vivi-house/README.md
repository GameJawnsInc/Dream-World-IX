# Vivi's house

A new field background made without a painter: a house for Vivi at the top of a path, in the manner of
Black Mage Village. It is the first room produced against [`../GUIDE.md`](../GUIDE.md), and it follows
the guide's stages and numbers, but by a different hand than the guide assumed: the room is built as a
3D scene in Blender on the field's own camera, rendered, and then painted over in code.

There are two pictures now: the outside (field 31520) and the one room inside (field 31521). Talk to
Vivi on his doorstep and he asks you in; say yes and you are inside, say no and you stay where you are.

**Status: both fields are deployed to scratch slots. The owner walked the first version of the outside,
liked it and asked for a painterly pass and then for the inside. The brush strokes and the room are in,
and the invitation has been played end to end by the test harness (13 checks, all passed). The owner
then played both fields by hand and said "very cool".**

## What is in the picture

- The house is a stump-round hut of upright boards. Its roof is Vivi's hat: a wide floppy brim and a
  tall crown whose tip flops over, thatched in thin wood strips the way the village roofs are, with a
  rope hat band. Under the brim the upper wall is stained dark and two oval windows glow yellow.
- A paved path comes up from the bottom of the picture to a fan of deck boards at the door.
- Outside: a lantern on a bent post, a mailbox, a sign with a hat cut into it, a chopping stump with
  the axe left in it, a barrel, clay pots, stacked firewood, stick fences tied with cord, red
  mushrooms, and flowering vines on pale poles either side of the house.

**Inside.** The same round hut, cut open the way the game draws the village's huts from inside: the
front of the wall sawn down to a low stub, the front of the roof gone. A pot-belly stove with its pipe
going up through the hat, a bookshelf, a round table with a candle and an open book, a bed under a
patchwork quilt, a chest, a wash tub and broom, the staff standing in a big jar by the door, the spare
hat and a coat on pegs, drawings pinned to the wall, a lantern and bunches of herbs hung from a beam.
Daylight comes in as one bright arch from the doorway and an oval from each of the hat's two eyes.

## How it is made

| Step | File | What it does |
|---|---|---|
| Camera | `cam_export.py` | Reads the field's camera through the kit and writes it as Blender numbers, with 40 check points. |
| Plan | `plan.py` | Where the house, the door and the path are. The render and the walkmesh both read it. |
| Scene | `bl_scene.py`, `bl_lib.py` | Builds the scene and renders it. Refuses to render unless Blender's camera puts the check points where the engine's projection does (worst case here: 0.07 game px). |
| Paint-over | `finish.py` | Tone, haze, warm lights and saturation, with the value percentiles pulled onto the mood rooms' band; then the brush strokes; then cuts the plate, the front pieces and the lamp glow. |
| Brush strokes | `strokes.py` | Repaints the graded render in about a million strokes, coarse to fine, each one colour, each running along the forms. Called by `finish.py`. |
| Wiring | `wire_field.py` | Writes the walkmesh and the `[[layers]]` depths into the field.toml, and an overlay to look at. |
| Compare | `make_sheet.py` | The picture at game size beside three real village rooms (stays local: it holds game art). |
| Which picture | `rooms.py` | Names the two pictures and where each one's files live. `cam_export.py`, `finish.py` and `make_sheet.py` take `--room house` (the default) or `--room room`. |
| Inside: plan | `plan_room.py` | Where the wall, the door and each piece of furniture stand; the walkable floor is cut from it. |
| Inside: scene | `bl_room.py` | Builds and renders the room. It reuses the outside scene's materials, camera check and render setup. |
| Inside: wiring | `wire_room.py` | Writes the room's walkmesh and its whole field.toml: layers, arrival, Vivi, and the door back out. |
| The invitation | `invite.py` | A test-harness scenario that plays it in the game: say no, say yes, talk inside, walk back out. |

Regenerate everything (from the repo root; Blender 5.1, about four minutes of rendering on a mid-range
GPU and three more for the strokes):

    py studies/field-painting/vivi-house/cam_export.py
    py studies/field-painting/brief.py studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --mood bv_ent bv_csk bv_abr --out studies/field-painting/vivi-house/out/paint_brief
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag final --lamps 1 --spp 160
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag nolamp --lamps 0 --spp 160
    py studies/field-painting/vivi-house/finish.py --tag final --unlit nolamp
    py studies/field-painting/vivi-house/wire_field.py
    py studies/field-painting/check.py studies/field-painting/vivi-house/out/flat_final.png studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --brief studies/field-painting/vivi-house/out/paint_brief

The room, the same way (from the repo root):

    py studies/field-painting/vivi-house/wire_room.py
    py studies/field-painting/vivi-house/cam_export.py --room room
    py studies/field-painting/brief.py studies/field-painting/vivi-house/VIVI_ROOM/vivi_room.field.toml --mood bv_inn bv_wpn bv_csi --out studies/field-painting/vivi-house/out/interior/paint_brief
    blender -b -P studies/field-painting/vivi-house/bl_room.py -- --tag final --lamps 1 --spp 160
    blender -b -P studies/field-painting/vivi-house/bl_room.py -- --tag nolamp --lamps 0 --spp 160
    py studies/field-painting/vivi-house/finish.py --room room --tag final --unlit nolamp
    py studies/field-painting/vivi-house/wire_room.py
    py studies/field-painting/check.py studies/field-painting/vivi-house/out/interior/flat_final.png studies/field-painting/vivi-house/VIVI_ROOM/vivi_room.field.toml --brief studies/field-painting/vivi-house/out/interior/paint_brief

Regenerating does not give back the committed pixels. A second GPU render of the same scene differs
in the fourth decimal place, and the stroke pass turns that into a different set of strokes: the same
picture with different brushwork (measured on the outside plate: about a third of its pixels move by
more than 8 levels of 255). The art committed here is the art that was deployed.

`brief.py` needs `../out/style.json` and `../../field-art-pastiche/out/census.json` (see the guide's last
section). `out/` is not committed: it holds the renders and the brief's boards of game art.

## The brush strokes

The first version smoothed the render with a filter. It read as a clean render, and the owner's note
after walking it was that it wanted a painterly pass. `strokes.py` is that pass. It is Hertzmann's 1998
method: start from a toned ground, block the picture in with a wide brush, then go over it with smaller
brushes only where the canvas is still too far from the picture. A stroke takes one colour where it
starts and follows the form (along a plank, along a blade of grass) until the canvas under it already
matches better than its colour would.

What `finish.py` adds around it, each for a reason seen while tuning:

- **Pieces are painted apart.** Every front piece has its own canvas and is laid back through its own
  mask, so no stroke crosses a silhouette. The front pieces still equal the plate pixel for pixel.
- **Both renders get the same strokes.** The lamps-out render is repainted with the plan made for the
  lit one, so the glow layer is still only what the lamps added.
- **Colour varies stroke to stroke.** Real village art is broken colour at the size of a game pixel;
  identical strokes side by side looked like plastic.
- **The drawing and the accents come back.** Along the render's strongest edges, and wherever a stroke
  came out visibly lighter or darker than the render, the render shows through. Without this the door
  knob, the gaps between grass blades and the hat cut into the sign all went grey.
- **Values are matched at game size.** Strokes average small lights and darks away, so the last tone
  curve is fitted to the picture averaged down to game pixels, which is where `check.py` reads it.

`py studies/field-painting/vivi-house/strokes.py <in.png> <out.png>` repaints any picture, for a look.

## The room, and how you get into it

**Staging.** A cut-away has to be open to the camera and closed to the light. So the whole front wall
and the front of the roof are still in the scene as objects the camera does not see but the sun does,
with the door and the two eye windows cut in them. That is why the daylight in the room has the shape
of the door and the eyes, instead of flooding in where the wall is missing. One soft light under the
roof stands in for the daylight a real cut-away would let in; the candle, the lantern and the stove
are the additive layer, as the lantern is outside.

**Where the floor sits.** The game shows about half of this canvas's height at a time and follows the
player, so the walkable floor is placed in the middle rows. Then the wall above it and the deck below
it both come into view as the player moves. The room's centre is 650 units south of the world origin
for that reason and no other. (The half-canvas figure is read off harness frames, not from the engine
source.)

**Front pieces.** Two: the sawn-off front wall with the staff's jar, which is nearer the camera than
anywhere a walker can stand; and the beam with the lantern and herbs, drawn over anyone standing
north of it.

**The invitation.** Outside, Vivi's talk is a `[[choice]]`: the first row warps to the room, the last
row (which Cancel picks) only gets his answer. The room has one `[[gateway]]` on its doorstep that
leads back to the outside field's entrance 1, a `[[player.arrival]]` spot on the path below the door.
`invite.py` plays all of it in the game: 13 checks, all passed on 2026-12-06, covering both answers, the
arrival inside, Vivi's line inside, and the way back out. It checks the wiring. It does not judge the look.

## Why render instead of paint

The guide says the real rooms were 3D scenes, rendered, then painted over. An agent cannot do the
painting, but it can do the first two steps, and a render brings three things a generated image does not:

- **The camera is the field's camera.** The walkmesh is the floor the picture was rendered from, so it
  lies on the painted path by construction, not by fitting.
- **Front pieces come with their depth.** Each thing a character can stand behind is cut from the
  render's own object mask, hard-edged, and its layer depth is read at the spot where it stands.
- **The lamp glow is a real difference.** The scene is rendered twice, lamps lit and lamps out. The
  plate is the lamps-out picture and the additive layer is what the lamps added.

## What the check says

`check.py` against the three village rooms (entrance, the hut with the carved door, the pond): every
value, colour and warmth row sits inside the mood band or within its slack, and so do the four surface
rows the filtered version sat under or at the edge of (value step 6.6, hard steps 26%, detail at one game
pixel 5.1, detail finer than a game pixel 4.0). One row is still marked: about 5.6% of the picture is
flat at game size, against 2 to 5% in those rooms; it was 8% before the strokes. The village is among
the busiest art in the game. A clean check means only that the picture is not unlike the village in
these numbers.

The room, against three village interiors (the inn, the weapon shop, the hut by the entrance): every
value, colour and surface row is inside the mood band except two. About 17% of the picture is flat at
game size against 3 to 13% in those rooms (the roof's thatch and the shaded floor), and the brightest
value reads 82 against 86 to 88.

## The 1-pixel line down the fence (fixed)

The game loads each layer's PNG as one texture that wraps (Unity's default, wrap mode REPEAT), so each
edge blends with the opposite one. The Hollowmere art pass proved in the game that a front piece the frame
cuts, opaque along that edge, draws a 1-pixel line down its far side. Two pieces here were cut that way.
The fence is cut at the picture's left edge, so its line ran down its right edge, over the path. The birch
is cut at the top and left edges, so its lines run down its right edge and along its bottom. `ff9mapkit
lint` now warns about pieces cut that way, and it named both. `finish.py` now leaves a clear ring one game pixel (4 texels) wide round every
piece, and the two committed pieces were given it in place. Field 31520 is redeployed.

In the game (`ring_check.py`, the spawn and the doorstep, the same two frames before and after;
`ring_diff.py` compares them; `play1080.py` runs at 1920x1080):

- At 1920x1080, before the ring, a dark line 129 pixels long ran down screen column 656, which is the
  fence's right edge. With the ring it is gone. The only other change in either frame is column 34, at the
  picture's left edge, where the fence's art now stops one game pixel short of the frame.
- At the harness's usual 1280x720 the two runs matched at the fence's edge, and only column 23 at the left
  edge changed. That edge falls between two pixel centres there, about 3% across the wrap against 24% at
  1080p. Whether the line shows depends on the screen size.
- The birch was never on screen. From the doorstep, the highest point of the walk, the picture starts at
  canvas row 120, and the birch's lines are in rows 0 to 94.
- Calibration: two runs of the unchanged room differ by 0 pixels outside Zidane and Vivi.

## What it is not

- It is a render repainted by a program, not a painting. The strokes follow the render: they cannot
  decide that a corner should be simpler, or put in a mark the scene did not have. At full size the
  shapes under the paint are still geometric leaves and grass.
- The strokes are softer than the real rooms at full size. Beside a real village room the real one has
  harder small darks and more grit.
- The owner's verdict after playing both was two words, "very cool". Nothing more specific about the
  brushwork or the room's feel has been said yet.
- The room's furniture is simple turned and boxed shapes. It reads at game size; close up it is a
  stage set.
