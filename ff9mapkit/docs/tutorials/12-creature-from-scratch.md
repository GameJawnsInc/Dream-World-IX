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
read §6 first. It replaces steps 1 and 3.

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
- **The front of the model points to -Z.** An NPC with `face = 0`, the default, then looks toward the
  camera. In the preview, yaw 0 shows the front.
- **Name the bones `bone000`, `bone001` and so on,** with `bone000` as the root. Animations find bones by
  these names. Build the mesh around the bones in their rest position, with at most 4 weights per
  vertex.
- **Use one mesh.** The game can switch off a small separate part when the character appears, so merge
  every part into a single mesh.
- **Check the triangle winding.** The preview draws both sides of a triangle, so a mesh wound the wrong
  way looks fine there. In the game you see into the model: the side facing you is missing and the
  inside of the far side shows. With Memoria's shaders turned on, it comes out nearly black instead. `calibrate_winding` measures the right direction from a real
  model.
- **Check the texture's direction.** `v=0` is the bottom of the image. If the preview shows the texture
  upside down, flip `v`.
- **Put the texture seam at the back.** Where a texture wraps around a shape, its two edges meet. Give
  that line two sets of vertices, one for each edge. Otherwise the whole texture is squeezed into one
  narrow strip.
- **Look at the preview before you deploy.** The script writes `boletta_preview_*.png`: front,
  three-quarter, side and back. They show mistakes in the geometry, UVs and texture. They do not test
  the FBX import or the skinning, which only the game can show.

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
yours may differ. The example's field file says 60000, the key you get in a folder with no other new
clips.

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
`4004`. Boletta stands there facing you, bobbing and swaying on her own clip. When you walk
in front of her, she turns to look at you.

## 5. Redeploys keep your anim registration

You do not need to run step 3 again after each deploy. A deploy replaces only the `DictionaryPatch.txt`
lines that belong to its own field, so the clip's line stays. Running the script again is harmless: the
same clip keeps the same key.

If the creature ever tumbles or stands frozen after a relaunch, check that its `3DModelAnimation <key>`
line is still in the mod folder's `DictionaryPatch.txt`, and that `anims` uses the same key.

## 6. Blender instead of Python

This replaces steps 1 and 3:

1. Export a model whose skeleton you want to use:
   `ff9mapkit model-gltf GEO_MAIN_F0_VIV --out start.glb`. The bones have readable names
   (`bone012_R_hand`). Add `--plain-bones` for `bone012`. Both import back.
2. In Blender, replace the geometry, keep the armature, and export a `.glb`. Vivi's front points to
   +Y in Blender, so he faces away in the Front view. Build your creature facing the same way he does.
   Give every vertex a weight.
3. Import it at the new id: `ff9mapkit model-import yours.glb --like GEO_MAIN_F0_VIV --id 6300
   --no-anims --deploy <a scratch folder>`. `--no-anims` brings in only the mesh and textures.
   Give the folder's full path, because a bare name means a mod folder inside your game. `--like` names
   the model whose skeleton you started from. The command prints where it wrote `6300.fbx`.
4. Point step 2's `[[mint]] fbx =` at that `6300.fbx`. Add `anims_from` to the same block, so your
   creature plays the animations of the model it came from:

   ```toml
   [[mint]]
   id = 6300
   name = "GEO_NPC_F1_M300"
   fbx = "C:/.../6300.fbx"           # the path step 3 of this list printed, with forward slashes
   anims_from = "GEO_MAIN_F0_VIV"    # Vivi's stand, walk, run and turns
   ```

5. Skip `make_creature_anims.py`. Its clip fits Boletta's skeleton only, and it turns a creature on
   Vivi's skeleton upside down.
6. Place the creature as in step 4 of this page, but leave the `anims` line out of the `[[npc]]`. Then
   deploy and relaunch.

`model-anim-new` makes clips from a Blender action, but only for the game's own models. For a minted
model, write a clip in Python, as `make_creature_anims.py` does. A curve replaces the bone's own pose, so
start each curve from the rest position and rotation of the skeleton you borrowed.
`ff9mapkit.models.extract.read_model("GEO_MAIN_F0_VIV")["bones"]` lists them.

## Troubleshooting

| Symptom | Meaning |
|---|---|
| invisible | the game rejected the FBX: check `Memoria.log` in the game folder for the import error |
| the creature tumbles over and over, or its head spins | no clip is playing: the key in `anims` isn't registered (see §5). `Memoria.log` shows a `KeyNotFoundException` |
| upside down, but standing still or bobbing | the clip was made for another skeleton (see §6) |
| the creature shows its back | the model's front points to +Z: turn it around, or set `face = 128` on the NPC |
| distorted or exploded geometry | the weights point at the wrong bones, or the mesh wasn't built around the rest position |
| fine in the preview, see-through or nearly black in the game | the triangles are wound the wrong way: check that `calibrate_winding` could read your install |
