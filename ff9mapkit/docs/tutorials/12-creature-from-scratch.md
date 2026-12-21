# 12 — Create a creature from scratch

```toml
[tutorial]
track = "D"
goal = "An original mesh, rig, and animset on a minted id, placed as an NPC."
requires = ["game", "assets"]
```

Make a creature that contains no FF9 data: your own mesh, bones, weights, texture and animation. Then
place it in a field as an NPC that talks and plays its own idle animation. All of it runs on
**stock Memoria**.

The worked example is [`examples/boletta/`](../../examples/boletta/): Boletta, a knee-high mushroom
sprite. This page follows her files, and the same steps work for any creature.

> **This tutorial is mostly command-line.** You build the model with Python scripts and a terminal
> ([CLI.md](../CLI.md)). Placing the finished creature can be done in the Workspace: set an NPC's
> **Model** (under **Advanced options**) to the creature's id, `6300`. Its name is not accepted there.

**Prerequisites:** a repo checkout, because the installed package does not include the Boletta example,
and the kit set up with UnityPy. If you would rather sculpt in Blender than write geometry in Python,
read §6 first. It replaces step 1, and the later steps are the same.

## 1. Build the model as data

The model is a Python structure: bones, one mesh (vertices, normals, UVs, triangles, weights), a
material and a texture image. `make_creature.py` generates Boletta's and writes it out as an FBX file.
Run it from the checkout's root:

```powershell
py ff9mapkit/examples/boletta/make_creature.py
```

These rules apply to any model you build this way. The example's comments show each one in code:

- **Y points down.** The ground is `y=0` and the head has the most negative `y`. A knee-high creature is
  about 300 units tall. Adult characters are about 400 to 600.
- **Name the bones `bone000`, `bone001` and so on,** with `bone000` as the root. Animations find bones by
  these names. Build the mesh around the bones in their rest position, with at most 4 weights per
  vertex.
- **Use one mesh.** The game can switch off a small separate part when the character appears, so merge
  every part into a single mesh.
- **Check the triangle winding.** FF9 materials can hide a triangle's back side, so a mesh wound the
  wrong way is invisible in the game. `calibrate_winding` measures the right direction from a real
  model.
- **Check the texture's direction.** `v=0` is the bottom of the image. If the preview shows the texture
  upside down, flip `v`.
- **Look at the preview before you deploy.** The script writes `boletta_preview_*.png`. They show
  mistakes in the geometry, UVs and texture. They do not test the FBX import or the skinning, which
  only the game can show.

The script checks the FBX before it saves it, and stops with an error if the game could not read it.

## 2. Mint the model id

Minting gives the creature a new model id of its own, 6000 or higher. You do it with a `[[mint]]` block
in the `field.toml`. The part of the name after `GEO_` (here `NPC`) sets the model type and its folder:

```toml
[[mint]]
id = 6300
name = "GEO_NPC_F1_M300"
fbx = "creature/6300.fbx"     # the script's output; PNGs beside it ship automatically
```

Deploy the field once, so that the mod folder knows the new id:

```powershell
ff9mapkit deploy ff9mapkit/examples/boletta/boletta.field.toml --id 4004 --apply
```

`4004` is the example field's own id. The deploy replaces any field you already have there.

## 3. Author its animset

An NPC needs at least a `stand` clip. `make_creature_anims.py` builds Boletta's idle from curves and
adds it to the mod folder. Give it the full path of the folder you deployed into:

```powershell
py ff9mapkit/examples/boletta/make_creature_anims.py "C:\...\FINAL FANTASY IX\FF9CustomMap"
# -> clip ANH_NPC_F1_M300_IDLE key 60000
```

Note the key it prints, because step 4 uses it. The script takes the first free key in that folder, so
yours may differ. The example's field file says 60001.

If you write clips of your own:

- **Keep the key between 60000 and 65535.** The kit picks one in that range. The game cannot use a
  larger number for a field animation.
- **A position curve replaces the bone's position,** so include the bone's rest offset in it.
- **Bones you leave out are held in their rest pose.** The kit adds those channels for you. Without them,
  the game's own head-turning would add up on every frame and spin the head.

The clip is saved as `Animations/<model id>/<key>.anim` and registered with a `3DModelAnimation` line in
the folder's `DictionaryPatch.txt`.

## 4. Place it

```toml
[[npc]]
name = "Boletta"
model = 6300
pos = [-220, -350]
speaker = "Boletta"           # the name shown in the dialogue window
dialogue = "Grew here all by myself!"
anims = { stand = 60000 }     # the key step 3 printed
```

Run step 2's deploy again and **relaunch**, because the game reads new model ids and animation keys at
startup. Then go to the field. With the engine bundle, that is **~** → **Go** → **Warp to field** →
`4004`.

## 5. Redeploys keep your anim registration

You do not need to run step 3 again after each deploy. A deploy replaces only the `DictionaryPatch.txt`
lines that belong to its own field, so the clip's line stays. Running the script again is harmless: the
same clip keeps the same key.

If the creature is ever frozen after a relaunch, check that its `3DModelAnimation <key>` line is still in
the mod folder's `DictionaryPatch.txt`.

## 6. Blender instead of Python

This replaces step 1:

1. Export a model whose skeleton you want to use:
   `ff9mapkit model-gltf GEO_MAIN_F0_VIV --out start.glb`. The bones have readable names
   (`bone012_R_hand`). Add `--plain-bones` for `bone012`. Both import back.
2. In Blender, replace the geometry, keep the armature, and export a `.glb`.
3. Import it at the new id: `ff9mapkit model-import yours.glb --like GEO_MAIN_F0_VIV --id 6300
   --deploy <a scratch folder>`. Give the folder's full path, because a bare name means a mod folder
   inside your game. `--like` names the model whose skeleton you started from. The command prints where
   it wrote `6300.fbx`.
4. Point step 2's `[[mint]] fbx =` at that `6300.fbx`. Steps 3 and 4 stay the same.

`model-anim-new` makes clips from a Blender action, but only for the game's own models. For a minted
model, write the clips as in step 3.

## Troubleshooting

| Symptom | Meaning |
|---|---|
| invisible, and the field stutters | the game rejected the FBX: check `Memoria.log` in the game folder for the import error |
| visible but frozen in rest pose | the clip didn't attach: its key isn't registered (see §5) or is above 65535 |
| only the head moves (spins) | no clip is playing, as above, and the game's head-turning adds up |
| distorted or exploded geometry | the weights point at the wrong bones, or the mesh wasn't built around the rest position |
| fine in the preview, invisible in the game | the triangles are wound the wrong way: check that `calibrate_winding` could read your install |
