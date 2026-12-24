# 03 — An original-art field from scratch

```toml
[tutorial]
goal = "A from-scratch field with your own painted background."
requires = ["game", "gui", "image-editor"]

[[tutorial.ui]]
label = "Area (10–99)"
widget = "dlg:new-field"

[[tutorial.ui]]
label = "Camera pitch"
widget = "dlg:new-field"

[[tutorial.ui]]
label = "Point New Game here"
widget = "build_deploy.set_ng"
```

Make a field (one explorable screen) with a background you paint yourself. The Workspace creates a
walkable room with a camera and placeholder art. It then gives you templates to paint over, drawn
through that same camera, so a floor painted on the template lines up with the floor the player walks
on. This page is the short version. Depth layers, scrolling rooms and several cameras are in
[PIPELINE.md](../PIPELINE.md).

**Starting from:** a set-up toolkit ([SETUP.md](../../../SETUP.md)) and the Workspace open
(Start menu **Dream World IX (Workspace)**). You also need an image editor that can export PNG at
a fixed size.

If you already have a picture of a room, use **Fields ▸ Trace** instead: **Open a photo…**, click the
floor's outline, set the pitch, then **Generate field project…**. The rest of this page assumes you
paint from scratch.

## 1. Create the field

Click **Field ▸ New Field…** on the toolbar (or press **Ctrl-N**) and fill in:

- **Name**: the project name, e.g. `MY_ROOM`.
- **Destination**: the folder the project is created in. On an installed kit it starts at
  `Documents\Dream World IX`. **Browse…** picks another folder.
- **Field id**: leave it empty and the kit picks an id from the name. The same name always gets the
  same id, and the kit does not check it against rooms you already have. Look at **Deployed here** on
  **Play ▸ Build & Deploy**. If the id is taken, type another from 4000 to 32767, except 9000 to 9012,
  which the world map uses, and 16000, which is the game's ending.
- **Area (10–99)**: keep `11`. The game reads exactly two digits, so a shorter or longer number
  breaks the background. The box refuses those.
- **Camera pitch**: how far the camera tilts down, in degrees. The default is `48`. FF9's own
  fields go up to about 50, and most are between 15 and 30.

Click **OK**. The Workspace writes the project and opens it:

- `MY_ROOM\my_room.field.toml`, the project file, with a flat rectangular walkmesh (the invisible
  floor the player walks on) that matches the camera;
- `MY_ROOM\art\`, with a solid `back.png` and a checkerboard `floor.png`.

It builds as it is.

## 2. Deploy the placeholder first

Deploy before you paint, so you know the room works before you change its art.

1. Open **Play ▸ Build & Deploy** and choose **Deploy at its own id**. It puts this one field into
   your game's mod folder (normally `<game>\FF9CustomMap`) and leaves the other fields there alone.
   **Revert** undoes it. If another room already uses the id, the deploy replaces that room and says
   so in the Output console. **Install to game** also works and backs up the whole folder first.
   **Test slot** is for a throwaway try: the field plays at the slot's id instead of its own.
2. Press **Deploy** (**F9**), the button at the right end of the row above the tabs.
3. Relaunch the game once. The game only learns a new id at startup. Later deploys to the same id
   don't need it.
4. Go to the room. With the Dream World IX engine bundle, press **~** → **Go** → **Warp to field**
   → your id. On stock Memoria, use a New Game instead:
   1. Open the **Advanced** drawer further down the same tab. It starts closed in Guided mode.
   2. In **New Game entry**, check that **Field id:** holds your id and click
      **Point New Game here**.
   3. Relaunch and start a New Game. **Revert New Game** puts the normal opening back.

A from-scratch field runs on stock Memoria. The engine bundle only adds the `~` debug menu, which
makes each test quicker.

**What you should see:** a slate backdrop over a checkerboard floor, and your party walking on the
checkerboard.

## 3. Get a paint template

Press **Ctrl-K** and run **Paint template for MY_ROOM (trace-over art layers)…**. The row appears
once the field is open. It writes these files next to the `field.toml`:

- `paint_template_*.png`: transparent layers to paint over. `_grid`, `_outline`, `_height` and
  `_walkmesh` show the floor, and there is one more per kind of content (for example `_spawn`).
- `paint_template.legend.json`: names each marker and how tall to paint it.
- `paint_template.import.jsx`: loads all the layers into Photoshop.
- `paint_template.manifest.json`: a list of what was written, for other tools.

Paint placed where the template shows the floor lands on the floor in the game. If you want NPCs and
other content marked on the template, add them first. You can run it again at any time.

## 4. Paint the layers

Paint over the template and export at 4× the game's canvas. A full layer is **1536×1792** pixels
(the game's canvas is 384×448). The new field already uses two layers, back to front:

- `art\back.png`: everything behind the characters (walls, sky);
- `art\floor.png`: the ground.

Save your art over those two files, with the same names and the same size, and deploy again.

Anything that should hide the player when they walk behind it needs a layer of its own. The Workspace
has no control for this yet, so you add a `[[layers]]` block to the `field.toml` by hand:

1. Press **Ctrl-S** to save the project.
2. Open `my_room.field.toml` from the project folder in Notepad or any text editor.
   **Fields ▸ Cutscene** also has an **Open .toml** button, in the Inspector on the right. Windows may
   ask which program to use the first time.
3. Add the block and save. The Workspace reloads the file the next time it saves, checks or deploys,
   and asks first if it holds unsaved edits of its own.

```toml
[[layers]]
image = "art/pillar.png"   # a foreground piece, same 1536x1792 canvas, transparent elsewhere
z = 200                    # depth: a smaller number is nearer the viewer
```

Every layer key: [`[[layers]]`](../FORMAT.md#layers-background-overlays-back-to-front).

## 5. Shape the walkmesh

The flat rectangle the field came with already matches the camera. The Workspace has no walkmesh
editor for this kind of field yet, so there are two ways to change it:

- Edit the four corners in the `[walkmesh]` block of the `field.toml`, opened as in §4.
- Model a `.obj` in Blender against your painted art. The
  [Blender add-on](../../blender/README.md) sets up the camera and exports the file.

The player's centre cannot get closer than about 80 units to a walkmesh edge. Where the player
should reach the edge of the painted floor, extend the mesh past it.

## 6. Add content, check, iterate

Add NPCs, gateways and events in the **Editor** tab as in [S2](s2-add-an-npc.md) and
[S3](s3-gateways.md). Click **Check** on the toolbar to validate the field. Findings appear in the
**Problems** panel.

Then work on the art: repaint, press **F9**, and in the game press **~** → **Go** → **Reload field**.
The kit cannot tell whether the art lands on the floor, so check it by walking around in the game.

**What you should see:** your painted room, with the party's feet on the painted floor as they walk
to its edges.

## From the command line

Everything above has a CLI form. `ff9mapkit new` is what **New Field…** runs, and
`paint-template` is what the Ctrl-K row runs. `guide` draws a single checkerboard guide
(floor frame, perspective grid, height poles) for any camera:

```powershell
ff9mapkit new MY_ROOM --area 11
ff9mapkit guide --pitch 48 --distance 4500 --fov 42.2 --png MY_ROOM\art\guide.png
ff9mapkit paint-template MY_ROOM\my_room.field.toml
ff9mapkit walkmesh verify MY_ROOM\my_room.field.toml
ff9mapkit lint MY_ROOM\my_room.field.toml
ff9mapkit build MY_ROOM\my_room.field.toml --out dist --mod-name MyRoom
```

`walkmesh verify` has no Workspace button. To install a build and reach it from the CLI, see
[01 §5](01-first-fork.md#5-reach-it-in-game). To deploy one id from a terminal and undo it later, see
[C3](c3-deploy-automation.md).

## Next

- Depth layers, light and shadow shaders, foreground pieces: [PIPELINE.md](../PIPELINE.md)
- Scrolling rooms and multiple cameras: [FORMAT.md](../FORMAT.md#camerascroll-optional--larger-than-screen-rooms)
- Choices and a cutscene for the room: [08 — Dialogue choices & a cutscene](08-dialogue-cutscene.md)
- A complete room built this way, with layers, camera and content:
  [`vivi-hut`](https://github.com/GameJawnsInc/Dream-World-IX/tree/master/ff9mapkit/examples/vivi-hut)
  on GitHub (the installed kit does not include the examples). Its art is flat placeholder colour, so
  use it to see the structure.
