# FF9 Map Kit — Blender add-on

Visually author a custom FF9 field's **camera** and **walkmesh** in Blender's 3D viewport, then
one-click export the pieces Dream World IX compiles into a Memoria mod (the Workspace's
**Build & Deploy**, or the [`ff9mapkit`](../README.md) command line). The
add-on is a front-end for the **spatial** layer: it produces `camera.bgx` + `walkmesh.obj` + a
`<name>.scene.toml` (placement) and scaffolds a `<name>.field.toml` (your logic — dialogue, story,
events) once; the build merges them. Scripts live in the Workspace's Editor (or the text file), not
Blender.

Targets **Blender 4.2+ / 5.x**.

## Install

**Two ways to get the add-on zip:**

1. **Download (easiest)** — grab the latest `ff9mapkit_blender-*.zip` from the project's
   [GitHub **Releases**](https://github.com/GameJawnsInc/Dream-World-IX/releases) page.
2. **Build from source** — run `python build_addon.py` (writes `dist/ff9mapkit_blender-<version>.zip`).

Then install the zip as an **extension** (the Blender 4.2+/5.x way — it's an extension with
`blender_manifest.toml` at its root):

> **Edit → Preferences → Get Extensions → ▾ (top-right) → Install from Disk…** → pick the zip.
> (Or just **drag-and-drop the zip onto the Blender window**.) Then make sure **FF9 Map Kit** is
> enabled in the list.

A **FF9 Map Kit** tab then appears in the 3D viewport sidebar (press **N** to open it).

> Note: use **Get Extensions → Install from Disk**, *not* the legacy *Add-ons → Install from
> Disk* — on 5.1 the legacy path reports “Modules Installed ()” and nothing appears, because
> this is an extension (manifest-based), not a legacy `bl_info`-only add-on.

You'll also want Dream World IX itself for the build step — the Windows installer
([SETUP.md](../../SETUP.md)) or `pip install "ff9mapkit[gui,assets]"`. The add-on exports; the
Workspace builds and deploys what it exported. (From a terminal: `ff9mapkit build …`, or
`py -m ff9mapkit build …` if the `ff9mapkit` command isn't on PATH.)

> **Export folder:** the *Export to* field defaults to `ff9field`, written **next to your saved
> `.blend`** (or `~/ff9field` if the .blend is unsaved). You can type an absolute path or browse to
> one. The export operator reports the exact folder it wrote to in the status bar.

## Workflow

The **FF9 Map Kit** sidebar panel walks top-to-bottom: **Camera → Walkmesh →
Background Art → Content → Export** (with **New Scene** / **Import Field** in a row above the boxes).
A typical pass:

1. **New Scene** — creates an FF9-posed camera and a flat `FF9_Walkmesh` plane on **z = 0**
   (FF9's floor is y=0, which maps to Blender's z=0). Press **Home** to frame it.
2. **Pose the camera** (*Camera* box) — set Pitch / Distance / FOV and hit *Pose Camera from Pitch/FOV*, or just
   move/aim the camera freely. The panel shows the derived **FF9 pitch + FOV** live, and warns
   (advisory) if the pitch leaves the validated range — see below. For a **larger-than-screen
   scrolling room**, tick **Scrolling room** and set **Canvas W/H** (e.g. `768 × 448` = 2× wide);
   the FOV stays measured at the 384 screen, so the painting just gets wider — see *Scrolling rooms*
   below.
3. **Get a paint guide** — two complementary aids for the current camera:
   - *Compute Paint Guide* (*Walkmesh* box) reports where the floor edges + your walkmesh land on the painted canvas,
     writes `guide.txt`, and draws a reference floor grid **plus vertical height guides** (poles at
     the floor edges + a ceiling box) in the viewport — so you can model/paint walls in perspective.
   - *Export Paint Template* (*Background Art* box) writes a transparent `paint_template.png` (floor outline + perspective
     grid + height guides) to trace over — paint your room on layers *under* it. It sizes to the
     **full painting** (so a scrolling room gets a wide template), and a multi-camera field gets one
     template per camera (`paint_template_cam00.png`, …).
     - Tick **Export as layers (+ content)** to instead write each guide as its own transparent PNG —
       `paint_template_grid.png` / `_outline.png` / `_height.png` — plus a `paint_template.manifest.json`
       listing them with a suggested opacity, so you can toggle each guide independently in your paint
       app. (CLI equivalent: `ff9mapkit guide --template --template-layers --png out/paint_template.png`.)
4. **(Human) paint the background layers** to that guide/template. Typical layers back-to-front: a
   **back** layer (everything behind the player), a **floor** layer, and optionally a **front**
   layer with a small `z` so it draws *over* the player (occlusion). Save PNGs (RGBA) — see the
   notes below.
5. **Load the art to model against** (*Background Art* box) — *Add Layer* loads a painted PNG as a
   camera background image and records it in the field's `[[layers]]`; the trash-can button next to it (*Clear Background Layers*) removes them. Smaller
   `z` previews in **front** (occlusion check), larger behind. View through the FF9 camera
   (*View ▸ Cameras ▸ Active Camera*, or Numpad 0) so the backdrop lines up with the frame.
6. **Model the walkmesh** — edit `FF9_Walkmesh` (stay on z=0 for a flat floor) into the walkable
   area, against the loaded backdrop. Keep it selected in the **Walkmesh** field. If you re-pose the
   camera, *Reset Walkmesh to Floor* snaps it back to a flat quad on the new floor frame to start
   over.
7. **Place content (optional)** — in the **Content** box (NPC / Gateway / Spawn buttons drop markers
   at the 3D cursor on the floor; select a marker to edit its props inline in the panel):
   - *NPC* drops an Empty (`FF9_NPC`). Move it where the NPC stands; set its model with `ff9_preset`
     (e.g. `vivi`; also editable in **Object Properties → Custom Properties**). For a non-preset model,
     delete `ff9_preset` and add `ff9_model` / `ff9_animset` / `ff9_anims` in the TOML after export.
     The NPC's **dialogue/logic is authored in the `<name>.field.toml`** (the logic side), joined to
     this marker by name — Blender is the spatial side and carries no dialogue. The scaffolded
     field.toml includes a `dialogue = "..."` line per NPC; it's optional (a silent NPC just drops it).
   - *Gateway* drops a wire quad (`FF9_Gateway`) — move/scale it over the exit on the floor, and set
     `ff9_to` (destination field id) + `ff9_entrance`. The player walks out across the quad's first
     edge, so orient that edge toward where they should step out.
   - *Event* drops an amber wire quad (`FF9_Event`) — a walk-in trigger for chests / levers / story
     events. Move/scale it over the trigger spot; set `ff9_message`, `ff9_set_flag` (-1 = none),
     `ff9_once` inline (or flesh out the actions — give_item/gil/requires_flag — in the editor).
   - *Spawn* places the single `FF9_Spawn` marker — where the player appears on entry (the DEFAULT
     arrival: an debug-menu warp, or any door without an Arrival marker). Set `ff9_face` to fix the spawn
     facing (0=south/toward the camera, 64=west, 128=north, 192=east; -1 keeps the default).
   - *Arrival* drops a per-door arrival marker (`FF9_Arrival_<n>`, a cone) — real FF9 fields land the
     player at a **different spot per door**, and this is that table (`[[player.arrival]]`). Set its
     `ff9_entrance` to match the `entrance =` the arriving gateway writes (the gateway ON THE OTHER
     field that warps here — or this field's own `ff9_entrance` on a return door), and optionally
     `ff9_face` for the arrival facing. One marker per entrance; the Spawn stays the fallback.
     Imported forks re-create these from the donor's real table automatically.
   - *Waypoint* drops a named point (`FF9_Waypoint`) — set `ff9_name`, then reference it from a
     cutscene by name (`walk = "<name>"` / `path = ["a", "b"]`) instead of typing coordinates. (A
     plain `walk` auto-routes around obstacles; waypoints are for forcing an exact route.)
   Markers are read on export; their floor positions are taken from where you place them.
   - *Dialogue choices* (talk → a menu → branch) are **logic**, so you author them in the
     `<name>.field.toml` (open it in the Workspace's Editor → **Choices**), attached to an NPC by name. Place the NPC here in
     Blender; the scaffolded field.toml includes a commented `[[choice]]` example. Choices live only in
     the field.toml — re-exporting from Blender (which rewrites only the scene.toml) keeps them.
8. **Export Field** (*Export* box) — set the field `id` / `name` / `area` (leave *Text Block* at 0: the room
   then gets its own text, while a real FF9 block would overwrite that place's dialogue) and the
   *Export to* folder, then *Export Field* writes `camera.bgx`, `walkmesh.obj`, the painted PNGs, and
   **two TOMLs** (Godot-style — placement vs. script):
   - `<name>.scene.toml` — the **spatial** layer (camera, walkmesh, layers, spawn, and each marker's
     position/zone by name). A field.toml row with no name, such as each `[[gateway]]` that
     `ff9mapkit import` writes, is joined by its place in the list instead (`row = 0` is the first).
     **Overwritten every export**, so re-export freely.
   - `<name>.field.toml` — the **logic** layer (`[field]` + per-entity dialogue/conditions + events
     + dialogue choices). Written **only the first time** (a scaffold from your markers); after that
     it's *yours* and Export never touches it. Edit dialogue, story flags, events, and choices here
     (the Workspace's Editor, or a text editor).
8b. **Multi-camera (optional)** — for a field that cuts between camera angles as you walk (FF9
   streets/plazas). In the **Camera** box, **Add Camera** drops another FF9 camera (set its own
   *Yaw/Pitch/FOV* + *Pose Camera from Pitch/FOV*; select a camera to edit it). Give each camera its own painted
   background via **Add Layer**, then set that layer's **cam** index in the layer row. In **Content**,
   **Cam Zone** drops a blue zone — set `ff9_to_camera` (which camera to switch to) and place it over
   that camera's area; **zones must not overlap**. Export emits a `[[camera]]` array (camera 0 =
   default at load), per-layer `camera`, and `[[camera_zone]]` switches.
9. **Build** — open `<name>.field.toml` in the Workspace (**Field ▸ Open Field…**), then
   **Play ▸ Build & Deploy** → **Install to game** → **Build / Deploy** (**F9**). The build auto-merges
   the sibling `<name>.scene.toml` by entity name (scene = where, field = what); the Editor marks
   what came from Blender (**F5** re-reads it after a re-export). Then play. From a terminal:
   `ff9mapkit deploy <name>.field.toml --id N --apply`.

## Fork an existing FF9 field (Import)

Instead of starting from a blank plane, **Import Field** loads a project forked first in the
Workspace's **Fields ▸ Import** tab (or with `ff9mapkit import <field> --out <folder>`). Two flavours,
picked by the Import tab's *Art* choice:

- **BG-borrow** (`ff9mapkit import …`) — the engine renders the *real* field's art + walkmesh +
  camera; you only place NPC/gateway/spawn markers on top. The panel shows *forked from … (BG-borrow)*.
  Export writes a borrow `field.toml` (no scene/art — it can't be repainted).
- **Editable fork** (*Editable scene*; `ff9mapkit import … --editable`) — a full **custom scene** over the real field:
  the real camera, the walkmesh, and the background split into **one layer per depth** (occlusion +
  light/shadow shaders preserved). The panel shows *editable fork (custom scene)*. Import poses the
  exact camera, loads the per-depth art as the camera backdrop, and builds the real (multi-floor,
  color-coded) walkmesh to model against. Now you can:
  - **reshape the walkmesh** (move/add verts within a floor; for a multi-floor field, leave the
    cross-floor seam edges where they are — they're re-attached by world position on build),
  - **repaint any `layer_*.png`** (a single depth) without touching the others,
  - **place content**, then **Export Field**.

  Export preserves the exact `camera.bgx`, re-writes `walkmesh.obj` from your edits, and emits a
  `field.toml` with `[walkmesh] obj + frame = "world"` (and `+ links` for a multi-floor field, so a
  reshape stays connected) — **no character offset** (a forked real field is already in the engine
  frame). Build it exactly as above. This matches the CLI `import --editable` output, so
  a Blender re-export and a CLI build produce the same field.

**Multi-camera fields** (a field that cuts between camera angles — streets, plazas, the Crystal
World). Import drops **every** camera as its own object (`FF9_Camera`, `FF9_Camera_01`, …), each
posed and framing the walkmesh region *it* covers — so a floor that lives on camera 1 is no longer
off-screen. A lightweight import also ships each camera's **own painted backdrop**
(`background_cam01.png`, …), attached to that camera. To inspect one: select it in the Outliner and
click **View Selected Camera** (Camera box) — it sets that camera active, looks through it, and
matches the render resolution to *its* range (one global resolution can't frame cameras of
different aspect, so switch with this rather than the View menu). Note: repainting a multi-camera
field via `--editable` captures **camera 0 only** (the fork warns); for a faithful multi-camera
fork use a **Verbatim** fork (`--verbatim`; it keeps the real camera switching + all art).

## Walkmesh surfaces (footsteps + door strips)

Each walkmesh triangle has an attribute the engine reads: the **alternate footstep** sound (a wooden
bridge, a rug), **closed to the player** (stock's door strips, which the player can't step onto but
NPCs and his own cutscene walks can cross) and **closed to NPCs**. The **Surfaces** section of the
Walkmesh box marks them:

1. Tab into Edit Mode, switch to **face select**, and pick the faces.
2. Click **Footstep: Normal / Alternate**, or **Closed to: Player / NPCs / Both / Open**. A footstep
   click keeps the face's closed bits, and a closed click keeps its footstep, as a `[[surface]]` row does.
   **Clear (kit default)** unmarks a face.
3. Toggle **Preview** to colour the walkmesh by surface instead of by floor: grey = open, amber =
   alternate footstep, red = closed to the player, blue = closed to NPCs, purple = both, and black =
   unset. It uses Solid shading by *Attribute*; turning it off returns to the floor colours.

The marks live on the mesh as an integer face attribute, `ff9_tri_flags`, holding the triangle's raw
triFlags. **0 means unset**: a face you add starts there, and Export writes no tag for it, so the build
decides (a fork's carried donor attribute, else plain). **Import Field** fills the attribute from the real
walkmesh, so an imported fork shows its donor's surfaces and keeps them face by face through a reshape.
Export writes each tagged face under a `usemtl ff9_tri_<hex4>` line in `walkmesh.obj`. A tag beats the
kit's fork carry. A mesh with no marks writes the same `walkmesh.obj` as before, byte for byte.

**A field.toml that ships `[walkmesh] bgi` never takes marks.** That walkmesh ships byte for byte, so Export
leaves it alone and warns if your marks differ from it. `ff9mapkit import --editable` writes
`bgi = "walkmesh.bgi"` by default. To mark or reshape, first switch the field.toml's `[walkmesh]` to
`obj = "walkmesh.obj"` (plus `links` and `frame = "world"`; the comment under it shows how), then
**Import Field**. A BG-borrow field walks the donor's own walkmesh, so marks there are a preview only.

The alternate footstep is silent until the player has a different sound for it: an import writes the
donor's pair into `[player] footstep` / `footstep_alt`, and a novel field sets `footstep_alt` itself
(`ff9mapkit/docs/FORMAT.md`, *Triangle attributes*).

## Reshape a battle map (3D)

Battle backgrounds are a **separate pillar** from fields — real textured 3D geometry, not a flat
painted plane — so they have their own loop in the *Battle Map (3D)* box.

1. Fork a battle map first: the Workspace's **Battles ▸ Battle** → **Fork a battle…** (or
   `ff9mapkit battle-import BBG_B013 --out <folder>`; add `--fork-scene <DONOR> --ship-as BBG_B<N>`
   to also mint a new scene). This writes a `BBG_B###.fbx` + its `image#.png` textures + a
   `battle.toml`.
2. **Import Battle** → pick that `BBG_B###.fbx` (or its `battle.toml`). The add-on loads each
   **Group_0/2/4/8** as its own editable mesh (with the textures applied for preview) into an
   *FF9 Battle Map* collection.
3. **Reshape** the meshes. The one rule: **keep the groups as separate objects named Group_0/2/4/8** —
   the engine classifies them by name (`Group_0`=additive, `Group_2`=ground, `Group_4`=subtractive,
   `Group_8`=sky). Don't merge or rename them.
4. **Export Battle** → writes an engine-faithful `BBG_B###.fbx` (the PSX group shaders set in-FBX,
   Mesh-typed nodes — *not* Blender's native FBX export, which would lose them), keeps the textures
   next to it, and scaffolds a `battle.toml` if there isn't one. Then build and deploy it as
   [tutorial 09](../docs/tutorials/09-battle-background.md) shows (the Workspace's **Deploy battle
   map**; from a terminal: `ff9mapkit battle-deploy battle.toml [--trigger-field N]`, which builds
   first).

Geometry (verts/UVs/triangles/textures) round-trips exactly; normals are recomputed from your edited
mesh on export. UV *seams* (per-corner UVs) aren't preserved — battle reshaping is geometry-first.

## Import / edit a character model (3D)

Character + field models are **another separate pillar** — rigged, skinned, animated Unity models, not
flat art — with their own *3D Model* box. Same division of labour as *Import/Export Field*: the add-on
does the **`.glb` in/out**, and Dream World IX does the game-file work (it reads/writes the game via
UnityPy, which Blender's Python doesn't have) — in the Workspace's **Assets ▸ Models** tab, or the
`ff9mapkit` command line. The add-on never runs the toolkit itself.

1. **Make a `.glb`** — **Assets ▸ Models** → pick the model → **Export .glb…** (from a terminal:
   `ff9mapkit model-gltf GEO_MAIN_F0_VIV --out model.glb`, a GEO name or id, `--anims auto|all|none`).
   It comes rigged + textured with the idle/walk/run clips.
2. **Import Model** → pick that `.glb` (it's plain glTF, so *File ▸ Import ▸ glTF 2.0* works too).
3. **Edit** — reshape the mesh, tweak weights, or pose/keyframe a clip (switch to the *Animation*
   workspace to scrub). Each FF9 part is its own named object, and bones come in with readable
   anatomical suffixes (`bone012_R_hand` — the kit's display labels; `--plain-bones` at export turns
   them off). **Keep the `boneNNN…` bone names** (label suffix included is fine) — the engine binds
   animation by the bone *number* in that name; don't invent your own names or add non-FF9 bones.
4. **Export Model** → a Save dialog for the `.glb` (optionally fill **Mod folder** / **Like** / **Mesh
   only** / **Selected only**). It writes the `.glb` with the exact glTF settings the kit expects and
   **copies the ready-to-run command to your clipboard**, e.g.
   `ff9mapkit model-import "…/model.glb" --deploy "<FF9CustomMap>"`.
5. **Bring it back** — on **Assets ▸ Models**, put the `.glb` in **Edited .glb:** and press
   **Import model** (or run the copied command in a terminal). One edited model round-trips its mesh **and** any changed animation
   clips (untouched clips keep the bundled version; *Mesh only* = `--no-anims`; onto a minted id, changed clips are left out, because they belong to the original).
6. In-game: **~ → Reload field** to see it (**RELAUNCH** FF9 if it's a brand-new minted id).

`Like` is normally left blank (the source model is auto-detected from the `.glb` stamp). If your kit
predates these commands (`invalid choice: 'model-import'`), update `ff9mapkit`.

## View a stock summon's cast (view only)

1. Make the cast (Windows, with the game installed), from either place:
   - the Workspace: **Summons** tab ▸ pick the summon ▸ **View in Blender** ▸ **Export cast**, then
     **Open folder** to find the files;
   - a terminal: `ff9mapkit summon-view make --ef 227` (227 is Bahamut). The panel's **Cast Command**
     button copies that command for an effect id you type.

   Either way the files land in `%LOCALAPPDATA%\ff9mapkit\summon-view\ef###_r0_player\` (### is the
   effect id) unless you chose another folder.
2. **Import Cast** and pick the `ef227_r0_player_cast.glb` it wrote. The add-on reads the
   `.view.json` beside it and sets the scene up first (15 fps, the cast's frame range, 320x240 with a
   border on the top 220 rows the game shows), then imports and makes the cast camera the scene camera.
   Press Numpad 0 and play.
3. The summoned **creature** comes in textured and animated where the game drew it. Its armature object
   (`ff9_cast_flight`) is the creature's flight: scaled to 0 on the frames the game does not draw it, and
   negative where the game draws it mirrored. Parts the summon hides on some frames (Ramuh) get their
   visibility keyed from the `.view.json` (add-on 0.9.34 or later).
4. The effect's **props** come in under the empty `ff9_cast_props`, one object per prop track
   (`ff9_prop_<geom>_<k>`), each scaled to 0 on the frames the game does not draw it. They are
   **textured** (add-on 0.9.36 or later): each prop wears the texture page, uv and colours the game drew
   it with most often, and its material is rebuilt as the game blends it -- alpha-cut opaque, additive,
   or (a subtractive prop) hidden or darkening what is behind it. Each prop's colour also follows the
   game's draw-by-draw fade and flash: Import Cast keys an `ff9_fade` property on the prop's object (for a
   prop drawn on several bones, on the mesh its armature skins), and its materials multiply it in -- in the
   viewport's Material Preview and Rendered shading as in an F12 render; a plain glTF viewer shows the
   unfaded colour. A face the game draws whole although it folds on screen carries
   its second half two-sided on a shape key of its own (`fold_q<face>`), keyed to collapse on the frames
   the game did not draw it. Faces the game never drew exactly, and
   faces that sample the effect's own render target (15bpp), stay grey placeholders. A textured cast
   switches the scene to the **Raw** view transform and marks its images **Non-Color**, the creature's
   too: the game blends in gamma space, and that is the only way Blender adds the colours the way the
   game does (the creature looks a little different from an untextured cast for the same reason). Keep
   Raw while you look: changing the view transform breaks the blends. It also turns EEVEE's shadows off
   (0.9.37): the game draws none, and the shadow pages EEVEE reserves around every blended prop filled
   its pool ("Shadow buffer full") and slowed the viewport. What the viewer still shows
   differently -- texels frozen at one frame, a prop's most-drawn look on every frame, gradients that
   saturate after blending, minified textures blurred, the soft edge of a cut-out opaque prop dithered
   (opaque props render Dithered so that they hide what is behind them, as in the game; past Blender's
   default 64 render samples, more samples do not smooth that edge) -- is listed in the `.view.json`'s
   `props` disclosures. Import Cast checks that `props` block: an older add-on refuses a textured cast ("re-export
   the cast" -- update the add-on instead). `summon-view ... --no-look` writes the props as grey
   placeholders (the cast add-on 0.9.35 imported, kept on Standard and sRGB); `--no-props` writes a cast
   without them.

The add-on never runs the kit: the capture needs the game's own effect plugin, outside Blender. The
file is view only; the kit's importers refuse it.

## Scrolling rooms (larger-than-screen)

Tick **Scrolling room** in the *Camera* box and set **Canvas W/H** (e.g. `768 × 448` = 2× wide).
Then author exactly as above — the add-on handles the difference:

- the camera keeps its normal focal length (the FOV is measured at the 384 screen; only the painting
  gets wider), posed with the scroll bounds baked in;
- the floor guide + paint template **fill the wide canvas** and the walkmesh starts spanning it;
- *Export Field* writes a wide-`Range` `camera.bgx` and adds `[camera.scroll] enabled = true`, so
  `ff9mapkit build` injects the engine's `EnableCameraServices` and Memoria pans the view to follow
  the player.

Paint the full-width canvas (content along the whole length so scrolling reveals it). Runs on stock
Memoria. See the CLI worked example `../examples/scroll-demo/`.

## Two things to know

- **The Blender render is a placement aid, not a pixel-exact preview.** FF9 uses a slightly
  non-square vertical scale (14/15) that Blender's square-pixel render doesn't show. The exported
  **camera is exact** (the math bakes that in), and the **paint guide** (`guide.txt` /
  *Compute Paint Guide*) is the source of truth for aligning your art.
  - **Known limitation — deep / multi-level walkmeshes** (vertical shafts, elevators, tall
    Y-scrollers, e.g. the Pandemonium elevator). The viewport fits the walkmesh to the art with a
    single *constant* camera nudge (Blender's pinhole ≠ FF9's exact 2D-BG projection). A constant
    nudge can't correct an error that grows with depth, so on a field whose world‑Y spans thousands
    of units the walkmesh **drifts toward the top/bottom** (the center stays aligned). This is the
    Blender **viewport only** — the exported **paint template** (`ff9mapkit paint-template`) and the
    in-game projection are exact (real FF9 GTE projection, render-frame Y). **Trust the PNG, not the
    viewport, for deep fields.** Left as-is deliberately: fixing the viewport would risk the proven
    editable-fork export round-trip.
- **Supported pitch range (advisory).** The in-game camera *and* the paint guide are exact at any
  angle — the projection is pure scale-1 math, with no per-pitch calibration. The ~0–50° range (where
  two thirds of the game's own backgrounds lie; the others look up or reach straight down) is an
  *authenticity* note, not a math limit. At very steep pitches the player's collision radius
  (~48u, which the character's centre can't cross) shows up as a visible inset along the
  foreshortened back edge. The panel warns but never blocks. If alignment ever looks off in-game,
  confirm with one in-game grid check; the paint guide is the source of truth.

## How it's built / trusted

The Blender↔FF9 camera + coordinate conversion lives in a **bpy-free `bridge.py`**, validated
offline (`tests/`): all 6 real FF9 cameras round-trip through Blender params and back within 1
unit, and an end-to-end dry run feeds a bridged camera + mesh straight through `ff9mapkit build`.
The `bpy` UI layer is a thin wrapper over that validated core.
