# Editing FF9 animations in Blender — a basic tutorial

Edit a real FF9 character's animation (a walk, a run, an idle, a gesture) by hand in Blender and play it in
the game. DLL-free: a loose `.anim` you produce **shadows** the bundled clip. This walks through editing
Vivi's **run**; the same steps work for any model + clip.

> The division of labour (same as the field tools): the kit reads/writes the game's data; the Blender add-on
> only moves the `.glb` in and out. In the Workspace, **Assets → Models** has the same steps as buttons
> (**Export .glb…**, and **Revert selected…** in its Deployed list); this page shows the `ff9mapkit` commands,
> which also let you route a single clip. Blender does the editing.

---

## 0. One-time: what you need

- The `ff9mapkit` kit with the model commands (run `ff9mapkit model-gltf --help`; if it errors with
  `invalid choice`, your kit is older than them — update it).
- The Blender add-on installed — optional but convenient; you can use plain
  **File ▸ Import/Export ▸ glTF 2.0** instead. Get the `ff9mapkit_blender-*.zip` from the
  [GitHub Releases](https://github.com/GameJawnsInc/Dream-World-IX/releases) page when the release
  carries it; otherwise build it from a source checkout with `python ff9mapkit/blender/build_addon.py`
  (it writes `ff9mapkit/blender/dist/ff9mapkit_blender-<version>.zip`). Installing the zip:
  [the add-on README](../blender/README.md#install).
- Blender 4.2+.

---

## 1. Export the clip to a `.glb`

Bring **just the run** so there's one thing to edit (add `--anims auto` for idle/walk/run/turns, or `all`):

```
ff9mapkit model-gltf GEO_MAIN_F0_VIV --anims run --out vivi_run.glb
```

`GEO_MAIN_F0_VIV` is Vivi (id `8`). See names with `ff9mapkit models`. The `.glb` is rigged, textured, and
carries the clip as a Blender **Action** named `run`.

## 2. Import it

- **Add-on:** FF9 Map Kit sidebar (`N`) ▸ *3D Model* ▸ **Import Model** ▸ pick `vivi_run.glb`.
- **or** File ▸ Import ▸ glTF 2.0.

She comes in Y-up at ~0.01 scale (a few metres tall). You'll see the armature + her mesh parts. Bones come
in with readable anatomical suffixes — `bone000_root`, `bone016_R_hand`, `bone023_crest_01` (Vivi's hat tip)
— derived automatically from the rig's rest pose. The suffix is a **display label only**: the engine still
binds by the `boneNNN` number, and the kit parses either form on the way back. (`model-gltf --plain-bones`
exports raw `boneNNN` names if you prefer.)

## 3. Find the animation

1. Switch to the **Animation** workspace (top tabs) — you get a Dope Sheet + timeline.
2. Select the **armature** (click Vivi's bones/rig), then enter **Pose Mode** (Ctrl-Tab, or the mode dropdown).
3. In the Dope Sheet header, switch its mode to **Action Editor**. The Action dropdown should show **`run`**.
   Pick it if it isn't already active. You'll now see the keyframes (diamonds) along the timeline.
4. Press **Spacebar** to play — she runs in place. The frame range is the clip's own length (~17 frames).

## 4. Edit keyframes (the basics)

Everything below is done in **Pose Mode** with a **bone selected**.

**Move an existing pose**
1. Scrub the timeline to a frame that has a keyframe (a diamond in the Dope Sheet).
2. Click the bone you want to change (e.g. an arm — `bone024`/`bone025` on Vivi).
3. **Rotate** it: press `R` (optionally then `X`/`Y`/`Z` to constrain), move the mouse, click to confirm.
   (Grab `G` for position — but for characters you almost always rotate bones.)
4. Re-key it: press **`I` ▸ Rotation** (or **Whole Character** to key everything). The diamond updates.

**Add a keyframe at a new frame** — scrub to the frame, pose the bone, `I ▸ Rotation`.

**Faster: Auto-Key** — enable the **record dot** ⏺ next to the timeline play controls. Now any pose change
keys automatically; just scrub to a frame and rotate.

**Adjust timing** — in the Dope Sheet, box-select keyframes and `G` to slide them along time.

**Delete a keyframe** — select it in the Dope Sheet, press `X`.

Play it back (Spacebar) as you go. Small changes read clearly at edit speed even if they blur at run speed
in-game.

## 5. Export back + deploy

- **Add-on (0.9.38 or later):** *3D Model* ▸ **Export Model** ▸ choose a save path (e.g. `vivi_run_edited.glb`). Optionally
  fill **Mod folder** (`…/FF9CustomMap`). It writes the `.glb` and **copies a command to your clipboard**.
- **or** File ▸ Export ▸ glTF 2.0 with **Format: glTF Binary (.glb)**, **+Y Up**, **Skinning** + **Animation**
  + **Custom Properties** all on and **Apply Modifiers OFF**. Under **Animation**, untick **Sampling Animations**.
  Left on, Blender rewrites every clip and the kit takes them all as edited. There is one exception: if a bone
  you animated has a constraint (such as IK), a driver, or a rotation mode other than Quaternion, leave it on, or that
  motion comes out wrong. Or bake first: **Pose ▸ Animation ▸ Bake Action** in Pose Mode, with
  **Visual Keying** and **Clear Constraints** ticked. (**Export Model** turns sampling on by itself for such a
  model and warns you. Every clip it exports then counts as edited, so leave **Export ALL actions** off if you
  changed one clip.) Leave the mode on *Actions*: every
  clip is exported, and the kit writes only the ones you changed. (If you pick *Active actions merged* instead,
  type the clip's name, such as `run`, in **Merged Animation Name**. Otherwise the kit can't tell which clip it is.)

Then run the copied command (or type it):

```
ff9mapkit model-import "vivi_run_edited.glb" --deploy "C:\...\FINAL FANTASY IX\FF9CustomMap"
```

It writes only the clips you actually **changed** as loose `.anim` overrides (untouched clips keep the
bundled version) and prints how many it wrote and the `Animations/<N>/` folder they went to. It also writes a
loose mesh override for the model (`Models/2/8/8.fbx` + its PNG textures for Vivi), even when you only edited
an animation; that copy is the unedited mesh, so it looks the same in-game.

## 6. Test in-game

**Relaunch FF9** (or use the debug-menu button below), then move Vivi so she runs. An animation change needs its
clip cache cleared: the engine caches loaded clips by file path (`AnimationClipReader.LoadedClips`) and a
plain field reload re-requests the same path, so it keeps the *cached* clip. Two ways to apply a re-deploy:

- **~ ▸ Go ▸ "Reload + animations"** (fast) — clears the clip cache and reloads the field, so the new `.anim`
  shows without leaving the game. (Needs the shipped/updated engine bundle; plain **Reload field** keeps the
  cached clip on purpose, for when you only changed the mesh — which *does* refresh on a plain reload.)
- **Relaunch FF9** (always works).

Revert in the Workspace: **Assets → Models**, pick the mod folder, **Refresh** the Deployed list, and
**Revert selected…** on both entries the import made: the *animation override* and the *model override* for
id 8. (CLI: `ff9mapkit model-deployed <mod folder>` lists the two; revert each with
`--revert 8 --kind anims` and `--revert 8 --kind override`. By hand: delete `Animations\8\` and
`Models\2\8\` under `FF9CustomMap\StreamingAssets\Assets\Resources\`.)

---

## Rules & gotchas (the load-bearing ones)

- **Start from File ▸ New and import the model ONCE.** Importing into a scene that already has the model
  stacks duplicate actions (`run.001`, `run.002`, …). They all route to the same clip. The import keeps the
  **edited** copy (a pristine duplicate can't win) and says so:
  `N animations map to key K (E edited) -- using the edited one`. If you edited more than one copy, only the
  last of them ships (the message adds `(last of several)`). Export Model defaults to the **active action
  only**, which avoids the collision; a clean scene is still the real fix.
- **A bone with only a couple of keyframes HOLDS that pose for the rest of the clip.** FF9 clips are ~0.5 s;
  two keys at frames 1–2 (~0.06 s) means the bone snaps there and holds for the remaining ~0.45 s = looks
  frozen. To change *part* of a motion, **keep the bone's existing keyframes** and modify only the ones you
  want (or Auto-Key and re-pose at those frames) — don't delete the rest of the curve. The export replaces a
  bone's whole curve with whatever keys you ship, so sparse keys = a held pose.
- **Keep the `bone000…` bone names.** The engine binds animation to bones **by name**; a renamed bone
  animates nothing. The kit's own label suffixes (`bone016_R_hand`) are fine — the number prefix is what
  matters on the way back — but don't invent your own names or add non-FF9 bones.
- **Keep the Action name** (`run`, `walk`, `idle`, …) — or its numeric anim key. The exporter routes each
  clip back to the right slot by that name (a stamped key, with a name→key fallback). A clip renamed to
  something unrecognized is **skipped with a warning** (never silently, but it won't ship).
- **Only what you change ships.** Edit-detection compares your curves to the original and writes just the
  edited clips. It catches rotation changes down to ~0.16°, plus position **and scale** edits (squash/stretch
  works). An untouched round-trip writes nothing, unless File ▸ Export ran with **Sampling Animations** on.
- **A new model id gets no clips.** Imported with `--id` onto a minted model, changed clips are left out: that
  model plays the original's clips, so writing them would change the original too.
- **Interpolation:** FF9 clips hold plain keys and no curve handles. Between two **Constant** or **Bezier**
  keys the import writes extra keys, 30 per second, so a hold stays a hold and an ease keeps its shape. The
  jump at the end of a Constant hold takes one frame (1/30 s).
- **Don't add bones** or a new mesh expecting the stock clips to drive them — animation editing edits the
  existing rig's motion. (New geometry is the mesh-edit loop; a new skeleton is out of scope.)
- **Scale/orientation:** leave the imported scale (~0.01) and **+Y up** as-is; the kit handles the
  FF9↔glTF conversion. Don't apply the armature or re-orient the whole rig. *(If you do move/scale/rotate the
  **Armature object**, import **refuses** it — FF9 can't carry a transform on the root bone — so either reset
  the Armature to identity or **Object ▸ Apply ▸ All Transforms** (Ctrl-A) to bake it into the bones + mesh.)*

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `invalid choice: 'model-gltf'` | Your `ff9mapkit` is older than the model commands — update it. |
| Export said `no routable key … skipped` | You renamed the Action to something unrecognized. Rename it back to the clip label (`run`) or its numeric key. |
| `N animations map to key K (E edited) -- using the edited one` | Duplicate actions from importing the model more than once. The edited copy ships, so this is a warning, not a failure; with `(last of several)`, only your last edited copy shipped. Start from **File ▸ New**, import once; keep Export Model's "Export ALL actions" **off**. |
| My edit didn't take / the run looks stock | The edited bone had too few keys and holds a pose (see above), or you edited several duplicate copies and a different one shipped. Clean scene + keep the bone's original keys. |
| "no changed clips to write" | Your edit was below the detection threshold, or you edited a different Action than the one exported. Re-check you edited the `run` Action. With an add-on older than 0.9.38, Export Model loses the clip's name: install the newer zip. |
| Clips you never touched were written too | The file was exported with **Sampling Animations** on. Untick it, or use the add-on's **Export Model**. Export Model also samples when a bone has a constraint, a driver or a rotation mode other than Quaternion; bake first (section 5) to avoid that. |
| Import: *"the object above bone000 … has a live transform"* | You moved / scaled / rotated the **Armature** object (FF9 can't carry a root-bone parent transform). Reset the Armature to identity, or **Object ▸ Apply ▸ All Transforms** (Ctrl-A), then re-export. |
| Change doesn't show in-game | ~ reload can keep a cached clip — **relaunch** FF9. Confirm the `.anim` landed under `Animations/8/`. |
| The `.anim` landed under a *different* `Animations/<N>/` than the model's id | Correct: many clips (especially NPC-variant idles/walks) live in a **donor** model's folder — the engine reads them from there, and the kit writes the override where the engine looks. Note a donor-folder clip is **shared**: the override affects every model that plays it (the import prints a warning naming the folder). |
| A limb animates nothing after editing | A bone got renamed (check for `bone024.001` etc.). Rename it back to `bone024`. |

---

Under the hood this is the same round-trip the CLI proves offline (`ff9mapkit model-anim` dumps/deploys the
raw JSON if you'd rather hand-edit numbers than use Blender). Deep notes: `docs/CUSTOM_MODELS.md` (Phase 2/3).
