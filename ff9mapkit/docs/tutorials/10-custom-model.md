# 10 — Edit a character model in Blender

```toml
[tutorial]
track = "D"
goal = "Round-trip a character model through Blender (mesh + textures)."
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

Round-trip a real FF9 model through Blender: export it (mesh, rig, textures, animations) as glTF,
edit it, and bring it back, either as an **override** of the original or as a **new minted model
id** that leaves the original untouched. All of it runs on **stock Memoria** (the engine's
loose-FBX model loader).

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)); the kit reads the
models from your own install. You also need Blender 4.2+ with the **FF9 Map Kit** add-on, a
separate zip ([install it](../../blender/README.md#install)). Open
**Dream World IX (Workspace)** from the Start menu. Design notes and limits:
[CUSTOM_MODELS.md](../CUSTOM_MODELS.md). The animation-editing half of this loop:
[ANIMATION_EDITING.md](../ANIMATION_EDITING.md).

## 1. Pick the model and export it

1. Open **Assets ▸ Models**. Type `vivi` in the search box (names, tokens and friendly names all
   work), or click **Cards…** to pick by picture. Click the model, for example `GEO_MAIN_F0_VIV`.
2. Under **Edit this model**, make sure the **Deploy into:** box holds a mod folder Memoria loads,
   such as `<game>\FF9CustomMap`. The kit fills it in with your game's mod folder when it finds one.
3. Choose **anims:** — `auto` embeds idle, walk, run and the turns; `all` the model's whole clip
   folder; `none` the mesh only.
4. Click **Export .glb…** and save the file.

The `.glb` embeds the skinned mesh, the bone rig, textures and the chosen clips. A clip that lives
in another model's animation folder (common for NPC variants, whose idle and walk usually belong to
the family's base model) is found there automatically. The `.glb` also carries a stamp (source id,
scale), so the return trip needs no extra settings.

**Only recolouring?** Skip Blender: **Export textures…** writes the model's textures as editable
PNGs. Edit them in any image editor (any size works, keep the names), then **Deploy reskin
PNG(s)…** ships them; the mesh is untouched. **Dump editable clips…** is the animation
counterpart, without the deploy button: it writes the model's clips as hand-editable `.anim` JSON,
and you copy the edited files into the mod's `Animations` folder yourself, as the tab's message after
the dump says ([ANIMATION_EDITING.md](../ANIMATION_EDITING.md)).

## 2. Edit in Blender

Open the `.glb` with **Import Model** in the **3D Model** box of the add-on's **FF9 Map Kit**
sidebar tab (press **N** in the 3D viewport), or with File → Import → glTF 2.0. Edit the
mesh (sculpt, extrude, retexture) and/or the animation keyframes. To keep the return trip valid:

- keep the **armature and bone names**: animations bind by bone name. The exported bones are named
  `bone###` with a readable suffix (`bone012_R_hand`); the suffix is fine, but don't rename bones
  or add your own;
- for a mesh-splice re-import, keep the **vertex count** compatible with the source;
- export with **Export Model** in the same box, or File → Export → glTF 2.0 with the armature
  included. **Export Model** exports only the active action, the clip you are editing; that keeps
  duplicate actions (left by importing the model more than once) from overwriting each other.
  Tick **Export ALL actions** only in a clean scene where you edited several clips on purpose.
  It also copies a `model-import` command to the clipboard; you can ignore it and use the
  Workspace's **Import model** below.

## 3. Import it back

**Override the original:** in **Assets ▸ Models**, put the edited file in **Edited .glb:** (Browse…
or drag it in) and click **Import model**. It reads the `.glb` stamp to find the source rig and
textures, writes the loose-FBX override into `Models/<type>/<id>/` in the **Deploy into:** folder,
and also writes back any **edited animation clips** as loose `.anim` overrides. If the stamp names
a different model from the one selected, the tab asks which to use.

Leave **Onto id:** blank for this: blank means "over the original model".

**A new model id instead,** leaving the original untouched:

1. Select the source model, set **Mint new id:** (6000 to 32767, clear of every real id; it steps
   off an id the folder already uses) and click **Mint from model**. This copies the selected model
   to the new id and registers it in `DictionaryPatch.txt`.
2. When the mint finishes, **Onto id:** fills in with the new id. Put your edited file in
   **Edited .glb:** and click **Import model**: the edited mesh lands on the new id.

**Onto id:** only takes an id already minted into the **Deploy into:** folder. An id that isn't
registered there would get mesh files the game never loads, so the tab refuses it and says to mint
first.

A minted id is a model like any other: to place it in a field, set an NPC's **Model** to `6000`
in the Editor (under **Advanced options** in Guided mode). The field also needs the clips the NPC
plays, because a minted id brings none of its own: select the source model on the Models tab and
press **Copy movement clips**, then paste the line it copies into that NPC's `[[npc]]` block in the
`.field.toml` (or type the same five clip ids into the NPC's **Movement clips**). Without them the
build stops with "no animations resolved". It can also be a custom playable
character's battle model ([tutorial 15](15-playable-character.md)).

**Deployed in this mod folder** lists what the folder now holds (overrides, reskins, mints,
animation overrides). Click **Refresh** to read it, and **Revert selected…** to delete an entry's
loose files so the original takes over again.

## 4. Verify in-game

- **A mesh or texture override:** with the engine bundle, press **~ → Go → Reload field** on a
  field that uses the model. No relaunch. Battle and weapon models load on battle entry; a relaunch
  is the sure path for those.
- **Edited animations:** **~ → Go → Reload + animations** re-reads the clips (engine bundle);
  without it, relaunch.
- **A minted id:** relaunch once, because `DictionaryPatch.txt` is read at startup.

**What you should see:** the edited mesh renders wherever the model appears: field, battle, or
both, depending on the GEO type.

## From the command line

For experts. The Models tab runs these underneath. The CLI also takes named clip lists for
`--anims`, which the tab's **anims:** menu does not.

```powershell
ff9mapkit models vivi                              # find the GEO name / id
ff9mapkit model-gltf GEO_MAIN_F0_VIV --out vivi.glb --anims all

# override the original model in-game:
ff9mapkit model-import vivi_edited.glb --deploy "<FF9>\FF9CustomMap"

# or mint a NEW model id and put the edited mesh on it, leaving the original untouched:
ff9mapkit model-mint GEO_MAIN_F0_VIV --id 6000 --deploy "<FF9>\FF9CustomMap"
ff9mapkit model-import vivi_edited.glb --id 6000 --deploy "<FF9>\FF9CustomMap"
```

`<FF9>` is your game folder. `--deploy` takes a path: a bare `FF9CustomMap` means a folder of that
name inside the terminal's current folder, not the game's.

`--anims "idle talk"` embeds named actions instead of a preset. `model-import` takes `--like` to
force a different source rig and `--no-anims` for the mesh only.

| step | command |
|---|---|
| browse models | `models`, `catalog` |
| export | `model-gltf` (glTF, the edit loop) · `model-export` (raw FBX) |
| textures only | `model-reskin` (`--export-textures`, then `--deploy … --texture`) |
| animations only | `model-anim` (dump/deploy loose `.anim` JSON) |
| new id | `model-mint` |
| return trip | `model-import` |
| custom-character animsets | `playable-anims` |
