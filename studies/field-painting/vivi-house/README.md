# Vivi's house

A new field background made without a painter: a house for Vivi at the top of a path, in the manner of
Black Mage Village. It is the first room produced against [`../GUIDE.md`](../GUIDE.md), and it follows
the guide's stages and numbers, but by a different hand than the guide assumed: the room is built as a
3D scene in Blender on the field's own camera, rendered, and then painted over in code.

**Status: deployed to scratch slot 31520 and walked by the owner, who liked it and asked for a painterly
pass. That pass (brush strokes, `strokes.py`) is now in and redeployed; it has not been looked at in the
game yet.**

## What is in the picture

- The house is a stump-round hut of upright boards. Its roof is Vivi's hat: a wide floppy brim and a
  tall crown whose tip flops over, thatched in thin wood strips the way the village roofs are, with a
  rope hat band. Under the brim the upper wall is stained dark and two oval windows glow yellow.
- A paved path comes up from the bottom of the picture to a fan of deck boards at the door.
- Outside: a lantern on a bent post, a mailbox, a sign with a hat cut into it, a chopping stump with
  the axe left in it, a barrel, clay pots, stacked firewood, stick fences tied with cord, red
  mushrooms, and flowering vines on pale poles either side of the house.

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

Regenerate everything (from the repo root; Blender 5.1, about four minutes of rendering on a mid-range
GPU and three more for the strokes):

    py studies/field-painting/vivi-house/cam_export.py
    py studies/field-painting/brief.py studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --mood bv_ent bv_csk bv_abr --out studies/field-painting/vivi-house/out/paint_brief
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag final --lamps 1 --spp 160
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag nolamp --lamps 0 --spp 160
    py studies/field-painting/vivi-house/finish.py --tag final --unlit nolamp
    py studies/field-painting/vivi-house/wire_field.py
    py studies/field-painting/check.py studies/field-painting/vivi-house/out/flat_final.png studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --brief studies/field-painting/vivi-house/out/paint_brief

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

## What it is not

- It is a render repainted by a program, not a painting. The strokes follow the render: they cannot
  decide that a corner should be simpler, or put in a mark the scene did not have. At full size the
  shapes under the paint are still geometric leaves and grass.
- The strokes are softer than the real rooms at full size. Beside a real village room the real one has
  harder small darks and more grit.
- The stroke version has not been judged in the game. One frame of the filtered version showed the
  plate, front pieces and walkmesh lining up at the spawn, and the geometry has not changed since.
