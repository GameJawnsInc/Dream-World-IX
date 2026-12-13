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

Make a field with a background you paint yourself. The Workspace creates a walkable room with
placeholder art and a camera, gives you trace-over templates projected through that camera, and
you paint over them. The floor you walk on is projected through the same camera, so paint that
follows the template lands where the player walks. This page is the short recipe; the full art
workflow (multi-layer depth, occlusion, scrolling, several cameras) is
[PIPELINE.md](../PIPELINE.md).

**Starting from:** a set-up toolkit ([SETUP.md](../../../SETUP.md)) and the Workspace open
(Start menu **Dream World IX (Workspace)**). You also need an image editor that can export PNG at
a fixed size.

Already have a picture of a room? **Fields ▸ Trace** turns a photo or painting into a field
instead: **Open a photo…**, click the floor's outline, set the pitch, then
**Generate field project…**. The rest of this page assumes you paint from scratch.

## 1. Create the field

Click **Field ▸ New Field…** on the toolbar (or press **Ctrl-N**) and fill in:

- **Name** — the project name, e.g. `MY_ROOM`.
- **Destination** — the folder the project is created in. On an installed kit it starts at
  `Documents\Dream World IX`; **Browse…** picks another folder of your own.
- **Field id** — leave it on auto; the kit picks an id in the custom band from the name. The same
  name always gets the same id, and nothing checks it against rooms you already have: look at
  **Deployed here** on **Play ▸ Build & Deploy**, and if the id is taken, type another from 4000 up.
  (A deploy over another room's id says so, and replaces that room.)
- **Area (10–99)** — keep `11`. The background loader reads exactly two digits of the area, so
  areas 0–9 black-screen and the box refuses them, and 100 or more.
- **Camera pitch** — the downward tilt in degrees. Real FF9 fields tilt down roughly 15–48°
  (steeper works); `48` is the default.

Click **OK**. The Workspace writes `MY_ROOM\my_room.field.toml`, placeholder art in `MY_ROOM\art\`
(a solid `back.png` and a perspective checkerboard `floor.png`, both matched to the camera), and a
walkmesh quad derived from that camera, then opens the project. It builds as it is.

## 2. Deploy the placeholder first

Deploy before you paint, so you know the loop works.

1. Open **Play ▸ Build & Deploy** and choose **Deploy at its own id**: it merges just this field
   into your game's mod folder (normally `<game>\FF9CustomMap`) at the id it declares, and
   **Revert** undoes just that deploy. It does not check whether another field already uses the
   id, so give the room an id of its own. **Install to game** works too (it rebuilds the whole
   folder, backed up first), and so does **Test slot** for a throwaway try.
2. Press **Deploy** (**F9**), the button at the right end of the row above the tabs.
3. Relaunch the game once. The first deploy of a new id has to register it; later deploys don't.
4. Reach the room. With the Dream World IX engine bundle, press **~** → **Go** → **Warp to field**
   → your id. On stock Memoria, open the **Advanced** drawer further down the same tab (it
   starts closed in Guided mode) and use its **New Game entry** section: check that its
   **Field id:** box holds your id, click **Point New Game here**, relaunch, and start a New Game
   (**Revert New Game** puts it back).

A from-scratch field runs on **stock, unmodified Memoria**. The engine bundle only adds the `~`
debug menu that makes iterating faster.

**What you should see:** a slate backdrop over a checkerboard floor, and your party walking on the
checkerboard.

## 3. Get a paint template

Press **Ctrl-K** and run **Paint template for MY_ROOM (trace-over art layers)…** (the row appears
once the field is open; a new field already has the camera it needs). It projects the camera,
the walkmesh and every content marker onto trace-over PNGs next to the `field.toml`:

- `paint_template_*.png` — transparent trace-over layers: `_grid`, `_outline`, `_height`, `_walkmesh`,
  and one per kind of marker (for example `_spawn`);
- `paint_template.manifest.json` — what was written, for the tools that read it back;
- `paint_template.legend.json` — names each marker and how tall to paint it;
- `paint_template.import.jsx` — loads them all into Photoshop as layers.

Pixels painted where the template shows the floor land on the floor in the game. Add NPCs and
other content first if you want their markers in the template; you can re-run it any time.

## 4. Paint the layers

Paint over the template and export at 4× the logical canvas: a full layer is **1536×1792**
(logical 384×448). The new field already wires two layers, back to front:

- `art\back.png` — everything behind the characters (walls, sky);
- `art\floor.png` — the ground plane.

Save your art over those two files, with the same names and the same size, and deploy again.

Pieces that draw **in front of** the player (occlusion) go in extra foreground layers. This step
has no Workspace control yet: add a `[[layers]]` block to the `field.toml` by hand. Press
**Ctrl-S** first, then open `my_room.field.toml` from the project folder in Notepad (or any text
editor). **Fields ▸ Cutscene** also has an **Open .toml** button, in the Inspector on the right; it
hands the file to Windows, which asks which program to use the first time, because nothing opens
`.toml` files by default. Save it there; the Workspace reloads the file the next time it saves, checks or deploys,
and asks first if it holds unsaved edits of its own. A smaller depth `z` is nearer the viewer:

```toml
[[layers]]
image = "art/pillar.png"   # a foreground piece, same 1536x1792 canvas, transparent elsewhere
z = 200
```

Every layer key: [`[[layers]]`](../FORMAT.md#layers-background-overlays-back-to-front).

## 5. Shape the walkmesh

The flat quad the new field came with already matches the camera. To shape real geometry, model
a `.obj` in Blender against your painted art (the [Blender add-on](../../blender/README.md) poses
the camera and exports directly), or keep the quad and change its corners in the `field.toml`'s
`[walkmesh]` block, opened the same way as in §4 (**Open .toml**). The Workspace has no walkmesh
editor for this kind of field yet.

The player has a collision radius of about 80 units, so their centre cannot reach a walkmesh edge.
Extend the mesh past the painted floor wherever the player should reach the visual edge.

## 6. Add content, check, iterate

Add NPCs, gateways and events in the **Editor** tab as in [S2](s2-add-an-npc.md) and
[S3](s3-gateways.md). Click **Check** on the toolbar to validate the field; findings appear in the
**Problems** panel.

Then iterate on the art: repaint → **F9** → in the game **~** → **Go** → **Reload field**. Only you
can judge whether the art lands on the floor, and only in the game.

**What you should see:** your painted room, with the party's feet on the painted floor as they walk
to its edges.

## From the command line

Everything above has a CLI form. `ff9mapkit new` is what **New Field…** runs, and
`paint-template` is what the Ctrl-K row runs. `guide` also renders a single checkerboard guide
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
[01 §5](01-first-fork.md#5-reach-it-in-game); the reversible per-id deploy from a terminal is
[C3](c3-deploy-automation.md).

## Next

- Depth layers, light/shadow shaders, occlusion detail: [PIPELINE.md](../PIPELINE.md)
- Scrolling rooms and multiple cameras: [FORMAT.md](../FORMAT.md#camerascroll-optional--larger-than-screen-rooms)
- Choices and a cutscene for the room: [08 — Dialogue choices & a cutscene](08-dialogue-cutscene.md)
- A complete room built this way, layers, camera and content:
  [`vivi-hut`](https://github.com/GameJawnsInc/Dream-World-IX/tree/master/ff9mapkit/examples/vivi-hut)
  on GitHub (the installed kit does not include the examples). Its art is flat placeholder colour,
  so it shows the structure, not finished painting.
