# Painting a field background

A working method for painting a new FF9 field background in Photoshop so that it sits beside the real
ones. It covers the order of work, the file setup, and the numbers to hit. The numbers are measured
from the art your install shows, which is the Moguri backgrounds: 673 real rooms, 666 of them read
from Moguri's pictures.

A visual companion, `visual.html` in this folder, shows the same material as figures: the value
ranges, the perspective lines, the pixel rule, the stages and the layer depths. It holds no game art.

**Status: written, not yet used.** Nobody has painted a room with this. The tools are tested offline
(section 9); the method is not. Expect to correct it after the first room.

## What this guide is and is not

It is a production method. Each stage has a job, a way to check it, and a number where one exists.

It is not a painting course. It does not teach brush handling, edge control or drawing. Where a
statement below comes from looking at rooms and not from measuring them, it is marked *(by eye)*.
Treat those as a starting opinion.

## 1. What the real backgrounds are

- **How they were made.** As far as public accounts go, the rooms were built as 3D scenes, rendered,
  and then painted over by hand, at a far higher resolution than the game shipped. That is general
  knowledge, not something I have a primary source for. The original high-resolution files are
  reported lost ([Moguri Mod, Wikipedia](https://en.wikipedia.org/wiki/Moguri_Mod)).
- **What that means for the look.** Perspective and lighting are rigid and consistent, as a render
  gives them. The surface is painterly. *(by eye)* Buildings read as solid rendered form; caves,
  forests and skies read as brushwork.
- **What your install shows.** Your install runs the Moguri backgrounds: the same pictures at 4 art
  pixels per game pixel. Every number, board and swatch in this guide is read from that art, not from
  the base game's. A new kit room is 384 x 448 game pixels; real rooms vary.
- **How Moguri differs from the base game.** It holds about 0.7 times as much detail below one game
  pixel as at it, so it is not a soft enlargement. Averaged to game size and compared room by room,
  it is about 2 points more saturated, about 1 point brighter in the lights, and about a tenth
  smoother from one game pixel to the next. Middle and shadow values are the same.

The practical rule that follows: **design at game size, finish at canvas size.** Every decision about
shape, light and colour has to read in a 384 x 448 view. The finish has to hold up at 1536 x 1792.

## 2. The numbers

All values are luminosity from 0 (black) to 100 (white). Saturation is the S of Photoshop's HSB
picker. Each row gives the middle half of rooms and the median, as the player sees the room with its
light layers on.

| | Lower quarter | Median | Upper quarter |
|---|---|---|---|
| Middle value of the picture | 14 | 21 | 33 |
| Shadow value (darkest tenth ends here) | 5 | 9 | 14 |
| Light value (lightest tenth starts here) | 36 | 54 | 72 |
| Brightest value (top 2%) | 60 | 78 | 90 |
| Share of the picture darker than value 10 | 4% | 14% | 32% |
| Share of the picture lighter than value 80 | 0.2% | 1.7% | 5.7% |
| Saturation, typical | 23 | 32 | 43 |
| Saturation, strongest tenth | 41 | 54 | 65 |
| Value step between neighbouring game pixels | 2.2 | 3.3 | 4.5 |
| Share of steps that are hard (over 8) | 6% | 11% | 16% |
| Share of the picture that is flat (4 x 4 game pixels, almost no change) | 15% | 28% | 44% |
| Detail finer than one game pixel (full-size art) | 1.3 | 1.9 | 2.6 |

What to take from the table:

- **The rooms are dark.** The typical middle value is 21 out of 100. A painting that feels correctly
  exposed on a white Photoshop canvas is usually far too light.
- **Near-white is rare.** In a typical room 1.7% of the picture is above value 80. It is a window, a
  lamp or a highlight.
- **Black is used.** A typical room has 14% of its area below value 10.
- **Colour is restrained.** Typical saturation is 32. The strongest tenth of the picture reaches 54.
- **Warm rooms dominate.** Orange is the leading hue family in 376 of 673 rooms.
- **Light is warmer than shadow** in 438 rooms, cooler in 173, about equal in 62.
- **Shadows carry more saturation than lights** in 405 of 673 rooms. Lights are paler, not more
  colourful.
- **More than a quarter of a typical picture is quiet.** Detail is not spread evenly.

Light layers (the blended overlays the engine adds on top of the art):

- 363 of 673 rooms have them. 346 use additive light. 45 use subtractive shadow, and some of those
  are only the black edge of a title card.
- They touch 16% of a typical picture (middle half: 6% to 32%).
- Where they touch, they raise the value by about 6 points.
- They move the room's middle value by less than half a point. They are accents on lamps, windows and
  shafts. They are not how a room gets its overall light.

Cameras and size (600 rooms with a usable walkmesh):

- Downward tilt: quartiles 1, 14 and 32 degrees.
- A standing person: 27 to 84 game pixels tall (tenth to ninetieth percentile).
- Lens: 36 to 54 degrees across (middle half).
- A typical room has 4 separate pieces that can hide a character.

A few places, for calibration (medians):

| Place | Shadow | Middle | Light | Saturation | Warm hues | Pixel step |
|---|---|---|---|---|---|---|
| Lindblum (LDBM) | 10 | 26 | 63 | 29 | 94% | 4.8 |
| Alexandria town (ALXT) | 11 | 33 | 70 | 31 | 95% | 4.2 |
| Alexandria castle (ALXC) | 7 | 15 | 35 | 22 | 97% | 2.1 |
| Dali (VGDL) | 16 | 38 | 70 | 32 | 92% | 4.7 |
| Treno (TRNO) | 5 | 14 | 36 | 33 | 91% | 3.1 |
| Cleyra (CLIR) | 13 | 36 | 80 | 40 | 60% | 6.2 |
| Madain Sari (MDSR) | 12 | 29 | 65 | 52 | 96% | 3.8 |
| Black Mage Village (BMVL) | 16 | 33 | 66 | 36 | 73% | 5.5 |
| Burmecia (BRMC) | 6 | 15 | 29 | 26 | 2% | 2.0 |
| Evil Forest (EVFT) | 6 | 12 | 30 | 42 | 0% | 1.9 |
| Ice Cavern (ICCV) | 15 | 35 | 73 | 44 | 0% | 2.8 |
| Terra (TERA) | 12 | 39 | 82 | 53 | 2% | 4.7 |

*(by eye, from two sheets of twelve rooms)*

- Forms are chunky. Beams are thick, mouldings are fat, corners are bevelled. Lines bow and lean a
  little. Nothing is ruler-thin.
- Every room has one clear main light, and the rest falls away. The edges of the frame are usually
  darker than the middle.
- Every surface carries a pattern at medium scale: planks, stones, tiles. The pattern stays inside
  the value of its plane. It never fights the light.
- Strong colour comes in small spots (a banner, a lamp, flowers) against quieter masses.

## 3. The worked room

One room is set up end to end as the example. It is a small interior seen from 30 degrees above.

| | |
|---|---|
| Canvas | 1536 x 1792 px (384 x 448 game pixels) |
| One game pixel | 4 canvas px |
| A standing person | about 210 px tall at the back of the floor, about 300 px at the front |
| Lines across the room | horizontal |
| Lines into the room | meet at (768, -177), just above the canvas |
| True verticals | meet at (768, 4116), far below the canvas |
| Horizon | above the canvas: no sky or far distance is visible |
| Layer depth on the floor | about 1230 near the front to about 1700 at the back |
| Mood rooms | Tantalus hideout, Madain Sari kitchen, Alexandria weapon shop |
| Mood targets | shadow 5 to 12, middle 25 to 28, light 53 to 75, saturation 37 to 54 |

Make it (from the repo root; `out/` is gitignored because the boards hold game art):

    cd ff9mapkit
    py -m ff9mapkit new PAINT_ROOM --dest ../studies/field-painting/out/worked --pitch 30 --id 31510
    cd ..
    py studies/field-painting/brief.py studies/field-painting/out/worked/PAINT_ROOM/paint_room.field.toml --mood lb_ttl ms_ktn_0 at_wpn

`brief.py` writes `paint_brief/` inside the project:

| File | What it is |
|---|---|
| `setup.import.jsx` | Builds the starting Photoshop document from the guide layers |
| `setup_preview.png` | The same guide layers flattened, to look at without Photoshop |
| `persp_cross.png`, `persp_depth.png`, `persp_vertical.png` | Lines toward each of the room's three vanishing points |
| `scale_people.png` | A standing person at up to 25 floor spots, each labelled with the layer depth there |
| `board_camera.png` | Twelve real rooms seen from nearly this camera, in the Moguri art |
| `board_mood.png` | The mood rooms at full size, side by side, with their colours |
| `mood_1_...png`, ... | Each mood room alone at full size, to keep open beside the canvas |
| `palette.aco`, `palette.png` | Sixteen main colours and four accents from the mood rooms |
| `brief.json` | All of the numbers, and the targets `check.py` reads |

For a room of your own, change `--pitch` (or edit `[camera]` in the field.toml), then pick mood rooms.
`--mood` takes any text that picks out exactly one real room's name (`ff9mapkit list-fields` shows
them; the worked room uses `ms_ktn_0` because `ms_ktn` matches two). The camera
board is chosen for you from the camera alone. The two boards do different jobs: the camera board
shows how things sit and how big they are from this angle; the mood board sets light and colour.

## 4. Set up the Photoshop document

1. **Build it.** File > Scripts > Browse..., pick `setup.import.jsx`. It makes a 1536 x 1792 document
   with the guide layers in order. Put them in a group named `guides`. This script has not been run
   in Photoshop here; if a layer is missing, drag the PNG in by hand. They are all canvas-sized.
2. **Add the painting groups** below `guides`, bottom to top:

   | Group | Blend mode | Becomes |
   |---|---|---|
   | `plate` | Normal | The whole room. Everything a character walks in front of. |
   | `front 1`, `front 2`, ... | Normal | One group per thing a character can walk behind. |
   | `light` | Linear Dodge (Add), filled with black | Glow and shafts. |
   | `shade` (optional) | Subtract, filled with black | Extra shadow laid over the art. |

3. **Add the value check.** Layer > New Fill Layer > Solid Color, pure black, blend mode Color, at the
   very top. Name it `values`. When it is on, the document shows luminosity only. With Window > Info
   open, the R reading divided by 2.55 is the value this guide quotes. Leave it off except to check.
4. **Add the three-value check.** A Posterize adjustment layer set to 3 levels, above `values`. With
   both on, the picture collapses to dark, middle and light.
5. **Open the game-size view.** Window > Arrange > New Window for the document. Set that window to
   25% zoom and leave it beside the working window. At 25%, one screen pixel is one game pixel. This
   is the view the design has to work in.
6. **Load the colours.** Swatches panel menu > Import Swatches..., pick `palette.aco`. This file is
   also untested in Photoshop; `palette.png` has the same colours with their hex codes.
7. **Put both boards on a second monitor**, or place them on a hidden layer to toggle.

## 5. The order of work

Each stage ends with a check. Do not start a stage until the one before passes; a later stage cannot
repair an earlier one.

### Stage 1. Plan

On paper or at game size, decide four things: the floor shape, where the doors are, what the main
light is, and what a character can walk behind. Sketch three or four versions at thumbnail size.

*Done when* you can say in one sentence where the light comes from.

### Stage 2. Construction lines

Work on a line layer in `plate`, with the guide layers on.

- The orange outline is the floor a character can reach. The walkable floor must lie inside what you
  draw as floor.
- Every line that runs across the room follows the orange fan. Every line that runs into the room
  follows the blue fan. Every upright follows the green fan. In the worked room, uprights lean
  outward toward the sides of the picture; that is correct for this camera.
- Draw each object first as a box standing on the floor grid.
- Size everything against the yellow people. Read door heights, table heights and step heights off
  the camera board rather than guessing.

*Done when* every object is a box on the grid, and a yellow person fits through every door.

### Stage 3. Shape pass *(by eye)*

Go over the boxes and give them the game's proportions: thicken beams and frames, bevel corners, let
long lines bow slightly, vary the stones and planks. Keep the perspective of stage 2.

*Done when* nothing in the room is thin, sharp or perfectly straight.

### Stage 4. Flat values

Turn `values` on. Fill each surface with one flat grey. Use four or five greys in total. Choose them
from the mood targets: in the worked room, most of the picture sits between 13 and 52, with the
middle near 26.

*Done when* the three-value view reads as the room at game size, with no lines showing.

### Stage 5. Light

Still in grey. Paint the main light: what it hits, what it misses, and the shadows things cast.

- Darken where surfaces meet and where things touch the floor. A piece with no contact shadow floats.
- Let corners and gaps go nearly black.
- Keep near-white for the source itself and a few highlights.
- Darken the edges of the frame slightly.

*Done when* `check.py` shows the shadow, middle and light values inside the mood band (section 7).

### Stage 6. Colour

Turn `values` off. Lay colour over the grey with layers in Color or Overlay mode, or with a Gradient
Map, using the swatches.

- Keep the big masses near saturation 35 to 55 for these mood rooms.
- Make the lit side warmer and paler; let the shadow side keep more colour.
- Spend the four accent swatches on small things only.
- Turn `values` on now and then. Colour must not have moved the values.

*Done when* `check.py` shows saturation and warmth inside the mood band, and the values still pass.

### Stage 7. Surface

Now paint material: grain, joints, cracks, wear, cloth.

- Work at 100% zoom with the 25% window in view.
- A mark narrower than 4 px disappears at game size. Marks that carry the design should be 4 px or
  wider. Finer marks are finish.
- Keep each surface's pattern within about 5 value points of the plane it sits on.
- Make the pattern follow the three fans. Planks and courses that ignore perspective are the fastest
  way to look wrong.
- Leave about a third of the picture quiet.

*Done when* `check.py` shows the detail rows inside the mood band.

### Stage 8. Cut the front pieces

A front piece is a **copy**, not a cut. Leave the plate whole.

1. Select the object with a hard edge (Feather 0). Copy it to its own `front` group.
2. Read its depth: find the yellow person nearest the object's base, and take the number beside it.
   A character standing nearer the camera than that spot is drawn over the piece; one standing behind
   it is hidden.
3. If the base runs a long way into the room, one depth cannot serve both ends. Split the object into
   two pieces, or keep characters off one side with the walkmesh.

Keep the edge hard. The engine drops nearly transparent pixels. As far as I can read its shader, it
also adds a half-transparent pixel's colour at full strength, so a feathered edge may show as a pale
fringe. I have not seen that in the game; a hard edge avoids the question.

*Done when* each front piece has a depth number written in its group name.

### Stage 9. Light layers

In the `light` group, on black, paint glow around each source and any shafts of light. Black adds
nothing; a colour adds itself to whatever is under it.

- Keep it small and dim. A typical real room has light on 16% of the picture, adding about 6 value
  points. A dark grey-orange is often enough.
- Do not use this layer to brighten the room. That belongs to stage 5.

*Done when* turning the `light` group off leaves a room that still looks lit.

## 6. Export and wire into the field

Save each of these as a PNG at full canvas size (File > Save a Copy..., PNG), with the guide layers
and both check layers off:

| File | Visible when saving |
|---|---|
| `art/plate.png` | `plate` only |
| `art/front1.png`, ... | that `front` group only (transparent elsewhere) |
| `art/light.png` | `light` only (it saves as the glow on black) |
| `paint_brief/flat.png` | everything, with `light` at Linear Dodge (Add): the picture as the player sees it |

Replace the `[[layers]]` blocks in the project's field.toml:

    [[layers]]
    image = "art/plate.png"
    z = 4000                              # behind every character: larger than any depth on the floor

    [[layers]]
    image = "art/front1.png"
    z = 1380                              # the depth number read in stage 8

    [[layers]]
    image = "art/light.png"
    z = 100                               # small: the glow also falls on characters
    shader = "PSX/FieldMap_Abr_1"         # additive; "PSX/FieldMap_Abr_2" is subtractive

Then:

    cd ff9mapkit
    py -m ff9mapkit lint ../studies/field-painting/out/worked/PAINT_ROOM/paint_room.field.toml
    cd ..
    py tools/deploy_field.py studies/field-painting/out/worked/PAINT_ROOM/paint_room.field.toml --id 31510

Id 31510 was free in the install when this was written; check before using it. A first deploy of a
new id needs a game relaunch; after that, the debug menu's Reload field picks up
repainted art. A layer set built this way (plate, a front piece, an additive light) lints and builds
here. A painted additive layer has not yet been looked at in the game from a from-scratch room, so
check the first one.

## 7. The mechanical check

    py studies/field-painting/check.py studies/field-painting/out/worked/PAINT_ROOM/paint_brief/flat.png studies/field-painting/out/worked/PAINT_ROOM/paint_room.field.toml

It prints each number for your picture beside two bands, and writes `paint_brief/check_sheet.png`:
your picture and the first mood room at game size, in colour, in value only, and in three values.

How to read it:

- **`low` or `high`** means the number is outside what your mood rooms span. Three rooms make a
  narrow band. A different real room with the same kind of light gets a few of these marks too. Ask
  whether you meant the difference.
- **`outside the game's band`** means fewer than one real room in ten does this. One such row can be
  a choice. Several are a problem.
- **No marks** means the picture is not unlike the game in these respects. It says nothing about
  whether the drawing, the design or the light is good.

Run it at the end of stages 5, 6 and 7, and on the finished picture.

## 8. The usual ways to go wrong

Each of these follows from section 2.

- Too light overall. Check the middle value before anything else.
- No black anywhere, or white used as a general light colour.
- Colour too strong across the big masses.
- Detail spread evenly, with no quiet third.
- Texture that ignores the perspective fans.
- Light that has no source in the picture.
- Design carried by marks under 4 px wide.
- Soft edges on front pieces.
- A front piece with no contact shadow under it on the plate.

## 9. What has and has not been tested

Tested offline:

- The light-layer reading was checked by eye on two rooms (lamp glow and window shafts land where
  they should).
- `check.py` was run on a mood room against its own brief (no marks), on a real room that was
  brightened, blurred and oversaturated (each marked in the right direction), and on the kit's
  placeholder art (marked on most rows).
- Two other real warm rooms drew 5 and 7 `low`/`high` marks against the three-room mood band, and
  one of them had one row `outside the game's band`. That is why the marks are worded as differences,
  not errors.
- A project with a plate, a front piece and an additive layer lints and builds.

Not tested:

- The method. No room has been painted with it.
- `setup.import.jsx` with the extra layers and `palette.aco`, in Photoshop.
- Anything in the game. Whether a painted room reads as native is a playtest question.

Known limits of the numbers:

- Seven rooms have no Moguri picture and were read from the base game. One very large room could not
  be measured at all.
- A few rooms load with a blackout layer that their script normally hides, so they measure darker
  than they play.

- Animated light layers are left out (58 rooms have them), so those rooms measure slightly dimmer
  than they play.
- Rooms that show a title card on load count its white letters as light.
- The detail measures see value only, at game size. They cannot tell good detail from noise.
- The statements marked *(by eye)* come from two sheets of twelve rooms.

## Regenerating the numbers

    py studies/field-art-pastiche/census.py       # cameras, for the camera board (about two minutes)
    py studies/field-painting/measure.py          # values, colour, lights, detail for every room (about ten minutes)
    py studies/field-painting/measure.py --stock  # the same from the base game's art, for the comparison
    py studies/field-painting/measure.py --summary

`measure.py` reads whatever art the install shows: the highest-priority mod's backgrounds when one is
active, the base game's otherwise. `--summary` prints which was read and how the two differ.

The camera readers live in the closed `field-art-pastiche` study and are reused here as they are.
