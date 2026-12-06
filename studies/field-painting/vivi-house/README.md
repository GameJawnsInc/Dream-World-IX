# Vivi's house

A new field background made without a painter: a house for Vivi at the top of a path, in the manner of
Black Mage Village. It is the first room produced against [`../GUIDE.md`](../GUIDE.md), and it follows
the guide's stages and numbers, but by a different hand than the guide assumed: the room is built as a
3D scene in Blender on the field's own camera, rendered, and then painted over in code.

**Status: built and checked offline. Not yet seen in the game.**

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
| Paint-over | `finish.py` | Tone, haze, warm lights, saturation and a brush-like smoothing, with the value percentiles pulled onto the mood rooms' band; then cuts the plate, the front pieces and the lamp glow. |
| Wiring | `wire_field.py` | Writes the walkmesh and the `[[layers]]` depths into the field.toml, and an overlay to look at. |
| Compare | `make_sheet.py` | The picture at game size beside three real village rooms (stays local: it holds game art). |

Regenerate everything (from the repo root; Blender 5.1, about four minutes on a mid-range GPU):

    py studies/field-painting/vivi-house/cam_export.py
    py studies/field-painting/brief.py studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --mood bv_ent bv_csk bv_abr --out studies/field-painting/vivi-house/out/paint_brief
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag final --lamps 1 --spp 160
    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- --tag nolamp --lamps 0 --spp 160
    py studies/field-painting/vivi-house/finish.py --tag final --unlit nolamp
    py studies/field-painting/vivi-house/wire_field.py
    py studies/field-painting/check.py studies/field-painting/vivi-house/out/flat_final.png studies/field-painting/vivi-house/VIVI_HOUSE/vivi_house.field.toml --brief studies/field-painting/vivi-house/out/paint_brief

`brief.py` needs `../out/style.json` and `../../field-art-pastiche/out/census.json` (see the guide's last
section). `out/` is not committed: it holds the renders and the brief's boards of game art.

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
value, colour and warmth row sits inside the mood band or within its slack. One row is marked: about 8%
of the picture is flat at game size, against 2 to 5% in those rooms. The village is among the busiest
art in the game (its rooms are outside the game's own band on that row); this picture is inside the
game's band. A clean check means only that the picture is not unlike the village in these numbers.

## What it is not

- It is a render with a paint-like finish, not a painting. At full size the giveaways are clean
  geometric leaves and grass, and surfaces that are tidier than a brush would leave them. At game
  size it sits much closer to the real rooms.
- Nothing here has been walked in the game. The additive glow layer, the front pieces' depths and the
  feel of the path under the player all need a playtest.
