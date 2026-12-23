# 10 — Edit a character model in Blender

```toml
[tutorial]
track = "D"
goal = "Edit a character model in Blender and bring it back (mesh + textures)."
requires = ["game", "gui", "assets", "blender"]

[[tutorial.ui]]
label = "Export .glb…"
widget = "models_doc.mdl_gltf_btn"

[[tutorial.ui]]
label = "Import model"
widget = "models_doc.mdl_import_btn"

[[tutorial.ui]]
label = "Mint from model"
widget = "models_doc.mdl_mint_btn"

[[tutorial.ui]]
label = "Export textures…"
widget = "models_doc.mdl_tex_btn"

[[tutorial.ui]]
label = "Deploy reskin PNG(s)…"
widget = "models_doc.mdl_reskin_btn"

[[tutorial.ui]]
label = "Dump editable clips…"
widget = "models_doc.mdl_anim_btn"

[[tutorial.ui]]
label = "Revert selected…"
widget = "models_doc.dep_revert_btn"
```

Take a real FF9 model into Blender, edit it, and bring it back. The edit can replace the original model,
or go on a **new model id** (a "mint") that leaves the original as it is. The model travels as a glTF
file (`.glb`), which holds the mesh, bones, textures and animations. All of it runs on
**stock Memoria**.

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)). The kit reads the models from
your own install. You also need Blender 4.2+ with the **FF9 Map Kit** add-on, a separate zip
([install it](../../blender/README.md#install)). Open **Dream World IX (Workspace)** from the Start
menu. Limits and technical notes are in [CUSTOM_MODELS.md](../CUSTOM_MODELS.md). Editing animations has
its own page, [ANIMATION_EDITING.md](../ANIMATION_EDITING.md).

## 1. Pick the model and export it

1. Open **Assets ▸ Models**. Type `vivi` in the search box (names, tokens and nicknames all work), or
   click **Cards…** to pick by picture. Click the model, for example `GEO_MAIN_F0_VIV`.
2. Under **Edit this model**, make sure the **Deploy into:** box holds a mod folder Memoria loads,
   such as `<game>\FF9CustomMap`. The kit fills it in when it finds your game.
3. Choose **anims:**. `auto` includes idle, walk, run and the turns, `all` includes every clip in the
   model's folder, and `none` exports only the mesh.
4. Click **Export .glb…** and save the file.

Some models, NPC variants above all, borrow their idle and walk from a related model. The kit finds
those clips by itself. The `.glb` also records which model it came from and its scale, so you don't
have to set them when you import it.

**To change only the colours,** skip Blender. **Export textures…** writes the model's textures as PNGs.
Edit them in any image editor. Any size works, but keep the file names. Then
**Deploy reskin PNG(s)…** puts them in the mod folder.

**To edit animation numbers by hand,** use **Dump editable clips…**, which writes the clips as `.anim`
text files. There is no deploy button for these. Copy the edited files into the mod's `Animations`
folder yourself, as the message after the dump says
([ANIMATION_EDITING.md](../ANIMATION_EDITING.md)).

## 2. Edit in Blender

Press **N** in the 3D viewport to open the sidebar, choose the **FF9 Map Kit** tab, and click
**Import Model** in the **3D Model** box. File → Import → glTF 2.0 works too. Edit the mesh, the
textures or the animation keyframes, within these rules:

- Keep the armature and the bone names, because animations find their bones by name. The bones are
  called `bone###` with a readable suffix (`bone012_R_hand`). Don't rename them or add your own.
- If you add geometry, weight it to the existing bones.

Export with **Export Model** in the same box (add-on 0.9.38 or later). File → Export → glTF 2.0 works too, with the armature
included and two settings changed:

- Tick **Include ▸ Custom Properties**. Without it the file no longer says which model it came from: the
  tab asks, and the command line needs `--like GEO_MAIN_F0_VIV`.
- Untick **Sampling Animations** (under **Animation**). Left on, Blender rewrites every clip, and clips
  you never touched count as changed. Leave it on if a bone you animated has a constraint, such as IK, a
  driver, or a rotation mode other than Quaternion. Without it, that motion comes out wrong. The other way is to bake
  first: in Pose Mode, **Pose ▸ Animation ▸ Bake Action**, with **Visual Keying** and
  **Clear Constraints** ticked. **Export Model** handles these bones for you, and warns you when it does.

About **Export Model**:

- **Export Model** exports only the active action, the clip you are editing. Importing a model twice
  leaves duplicate actions, and this keeps an old copy from overwriting your edit. Tick
  **Export ALL actions** only in a clean scene where you edited several clips on purpose.
- It also copies a `model-import` command to the clipboard. You can ignore it and use the Workspace
  as below.

## 3. Import it back

**To replace the original:** in **Assets ▸ Models**, put the edited file in **Edited .glb:** (Browse…
or drag it in), leave **Onto id:** blank, and click **Import model**. The mesh goes into
`Models/<type>/<id>/` in the **Deploy into:** folder, and any animation clips you changed go in with it.
If the file came from a different model than the one selected, the tab asks which to use.

**To make a new model id:**

1. Select the source model, set **Mint new id:** (6000 to 32767, which no real model uses) and click
   **Mint from model**. This copies the selected model to the new id and registers it in
   `DictionaryPatch.txt`. If the id is already minted in that folder, the tab asks before it replaces
   it.
2. When the mint finishes, **Onto id:** fills in with the new id. Put your edited file in
   **Edited .glb:** and click **Import model**. The edited mesh lands on the new id.

Only the mesh and textures go on the new id. It plays the original's clips, so any clips you changed are
left out, and the import says how many. To change the original's clips, import with **Onto id:** blank.

**Onto id:** takes only an id already minted into the **Deploy into:** folder. The game never loads a
model that isn't registered there, so the tab refuses it and tells you to mint first.

To place the new model in a field:

1. Set an NPC's **Model** to `6000` in the Editor (under **Advanced options** in Guided mode).
2. Tell the NPC which clips to play. A model minted on this tab doesn't bring any, and without them the
   build stops with "no animations resolved". Select the source model on the Models tab, click
   **Copy movement clips**, and paste the line into that NPC's `[[npc]]` block in the `.field.toml`.
   You can also type the same five ids into the NPC's **Movement clips**, under the same options.

A minted model can also be a custom playable character's battle model
([tutorial 15](15-playable-character.md)).

**Deployed in this mod folder** lists the replaced, reskinned and minted models in the folder, and the
edited animations. Click **Refresh** to read it. **Revert selected…** deletes an entry's files, so the
original comes back.

## 4. Verify in-game

- **A mesh or texture you replaced:** with the engine bundle, press **~ → Go → Reload field** on a
  field that uses the model. Battle and weapon models load when a battle starts. If yours doesn't
  change, relaunch. The game keeps each texture it has loaded until it closes, so relaunch to see a
  second change to the same texture.
- **Edited animations:** with the engine bundle, **~ → Go → Reload + animations** reads the clips
  again. Without it, relaunch.
- **A minted id:** relaunch once, because the game reads `DictionaryPatch.txt` at startup.

**What you should see:** the edited mesh wherever that model is used. Field and battle models are
separate, so an edited field model does not change the character in battle. Some characters also have
more than one field model for different parts of the story. Vivi has `GEO_MAIN_F0_VIV` and
`GEO_MAIN_F7_VIV`. The Output console names the others when you export, and each needs its own edit.

## From the command line

The Models tab runs these commands. `--anims` also takes a list of clip names, which the tab's
**anims:** menu does not, for example `--anims "idle talk"`.

```powershell
ff9mapkit models vivi                              # find the GEO name / id
ff9mapkit model-gltf GEO_MAIN_F0_VIV --out vivi.glb --anims all

# replace the original model in the game:
ff9mapkit model-import vivi_edited.glb --deploy FF9CustomMap

# or mint a new model id and put the edited mesh on it, leaving the original untouched:
ff9mapkit model-mint GEO_MAIN_F0_VIV --id 6000 --deploy FF9CustomMap
ff9mapkit model-import vivi_edited.glb --id 6000 --deploy FF9CustomMap
```

A bare folder name after `--deploy` means that mod folder inside your game. If the terminal's current
folder has a folder of the same name, that one is used instead, so give the full path if in doubt.

`model-import` takes `--like` to force a different source model and `--no-anims` for the mesh only. With
`--id` and a new id, changed clips are left out, because they belong to the original.

| step | command |
|---|---|
| browse models | `models`, `catalog` |
| export | `model-gltf` (glTF, for Blender) · `model-export` (raw FBX) |
| textures only | `model-reskin` (`--export-textures`, then `--deploy … --texture`) |
| animations only | `model-anim` (dump/deploy `.anim` files) |
| new id | `model-mint` |
| import | `model-import` |
| a custom character's battle animations | `playable-anims` |
