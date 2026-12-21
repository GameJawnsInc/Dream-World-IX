# 11 — Transplant your own model onto a summon (Blender round-trip)

```toml
[tutorial]
track = "D"
goal = "Put your own model on a stock summon's bones and camera."
requires = ["game", "blender"]
```

This tutorial replaces the creature in a stock FF9 summon with your own model. The summon keeps its
motion, its camera and its damage timing. As in [tutorial 10](10-custom-model.md), you export, edit in
Blender and bring the result back. Design notes: [SUMMONS.md](../SUMMONS.md). Every key:
[FORMAT.md — `[[summon]]`](../FORMAT.md#summon-optional-repeatable).

> **This tutorial is command-line and experimental.** The Workspace has no transplant controls yet,
> so run these commands in a terminal ([CLI.md](../CLI.md)). To look at a summon first, use the
> Workspace's **Battles ▸ Summons** tab. It shows the texture pages and exports the cast for Blender.

**Prerequisites:** the kit set up with UnityPy, Blender 4.2+, and the FF9 install. Then pick a lane:

- **hybrid** (recommended): your model follows the summon's own bones live. It needs the
  [Dream World IX engine bundle](../ENGINE.md) and the Steam version of the game's effect plugin.
  Arming it (step 5) is refused without both.
- **overlay**: works on stock Memoria.

Compare them in [Lane choice](#lane-choice-at-a-glance) before you start skinning.

## 1. Export the rig reference

Both commands below take Bahamut's effect number, `227`. The kit reads that effect from your install
and keeps a copy, `ef227.bytes`, in its summon folder, `%LOCALAPPDATA%\ff9mapkit\summons` on Windows.
You can also pass a path to an `ef###.bytes` you already have. To use another folder, set the
`FF9MAPKIT_SUMMON_DIR` environment variable to it.

```powershell
ff9mapkit summon-rig-ref 227 --out "$env:LOCALAPPDATA\ff9mapkit\summons\bahamut_rig.glb"
```

This is a **skeleton only**, with bones named `bone000`, `bone001` and so on. It is the armature you
skin your mesh onto.

To see how the summon moves while you work, export the whole creature too:

```powershell
ff9mapkit summon-export 227 --out "$env:LOCALAPPDATA\ff9mapkit\summons\bahamut_full.glb" --anims all
```

That one has the creature's own textures, so you can judge your art against it. Pass `--no-textures`
to leave them out.

Both files hold Square Enix's data, so keep them on your own machine. The commands refuse to write
into the repository, a mod folder or the FF9 install, and no flag overrides that.

## 2. Skin your mesh in Blender

Open `bahamut_rig.glb` and skin your mesh onto its armature.

- **Keep the bone names and the hierarchy exactly as exported.** A renamed or reparented bone stops
  receiving the summon's motion. The import refuses a renamed bone, a gap in the numbering or a
  second root. It does **not** notice a bone you moved to another parent, so don't move one.
- **Smooth weights are fine.** The stock creature uses one bone per vertex. Your mesh doesn't have to.
- **The pose you skin in is the pose your mesh looks whole in.** The rig comes in its rest pose, which
  is the neutral pose for most summons. Check it against the first frame of `bahamut_full.glb`. Skin
  at rest unless you want the model to look right in some other pose.

**Textures.** Use a bare file name in the material (`Thomas_d.png`, no folder). Textures inside a
`.glb` are extracted for you. For a ready `.fbx`, put the PNGs beside it, or list them with
`--textures`.

**Scale.** The rig is exported at 0.01 of the game's size, so it opens a few metres tall in Blender.
`summon-import` scales a `.glb` back up. If your model comes out the wrong size in the game, change
its `--scale` (default `0.01`). A ready `.fbx` ships as it is, so its mesh must already be in the
game's own units.

## 3. Bring it back — `summon-import`

```powershell
ff9mapkit summon-import thomas_skinned.glb --donor 227 --lane hybrid --private-ef 84 --mod-folder FF9CustomMap
```

`--private-ef` is the effect number your summon is cast under. Use `80`, `84` or `91`, which the game
leaves empty. If you leave the option out, the kit takes the lowest free number, `18`, and the game may
then apply the damage at once.

It takes a Blender `.glb` or `.gltf`, or a ready `.fbx`. It checks the bone names and the single root,
then writes your model into the mod folder, at `Models/<type>/<id>/<id>.fbx`. The overlay lane also
exports the summon's motion as animation clips and writes the files that list them.

- Add `--dry-run` to write into
  `%LOCALAPPDATA%\ff9mapkit\summons\m2_import_stage\<mod folder>` and leave the live mod folder
  alone.
- Every deploy writes `revert_summon_<id>.py` into the mod folder's `.summon-revert\` folder. Run it
  with Python to undo that deploy. It needs the kit installed.

## 4. Author the `[[summon]]` block

Add this to a field's `.field.toml`:

```toml
[[summon]]
donor = 227                    # Bahamut
model = "thomas_skinned.glb"    # a .glb is converted, as summon-import does; an .fbx ships as is
lane  = "hybrid"                # or "overlay" for stock Memoria
private_ef = 84                 # the effect number your ability will cast
```

For a summon other than Bahamut on the hybrid lane, also set `hide_mask` and `node_count`. Their
defaults (`"0x3"` and `93`) are Bahamut's; see
[FORMAT.md](../FORMAT.md#summon-optional-repeatable).

On the overlay lane, nothing hides the summon's own creature for you. List its mesh keys in
`hide_meshes` to hide it; the same section of FORMAT.md describes the key.

`ff9mapkit lint` and `ff9mapkit build` check this block and catch a wrong lane, an unknown donor or a
missing model file. They don't deploy the summon. `summon-import` (step 3) and `summon-deploy`
(step 5) do that. Both can read the block with `--from-toml your_field.toml`, but `summon-import` still
needs the model file on its command line.

Last, point your summoning ability at the new effect. Set the ability's `vfx1` to the block's
`private_ef` number (`84` here). Nothing sets it for you, and until it is set, casting the ability
doesn't play your summon. Abilities are `[[battle_action]]` blocks:
[BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

## 5. Arm the hybrid lane (hybrid only) and cast

```powershell
ff9mapkit summon-deploy --from-toml my_field.toml --arm
```

Step 3 and this step each deploy the model. If you ran step 3, first copy the `id` and `name` it
printed into the `[[summon]]` block. Otherwise this step makes a second copy at the next free id.

`--arm` switches the hybrid lane on in `Memoria.ini`, in a `[SfxHybrid]` section. It backs the file up
first and prints what changed. It refuses if your engine doesn't have the hybrid feature, or if your
game's `FF9SpecialEffectPlugin.dll` isn't the Steam build. In either case, use the overlay lane.
Without `--arm`, the command deploys the model and prints the section for you to read.

On the overlay lane, run the same command without `--arm`. There is nothing to switch on.

**Relaunch the game once**, on either lane: a new model id and the `[SfxHybrid]` section are both read
at launch. After that, later changes to the model or its motion show on the next cast, with no
relaunch. Cast the ability.

**What you should see:** your model flying the summon's own cast, under its camera.

## Design-risk flag — read before you invest hours in skinning

A model can follow every bone perfectly and still look wrong, because its shape doesn't suit the
motion. A boxy vehicle looks odd bending like a dragon, and so does a two-legged figure on a
four-legged walk. The kit can't judge that for you. Before you finish the art, play through every clip
in `bahamut_full.glb` and picture your model in each one.

## Lane choice, at a glance

| | hybrid (default) | overlay |
|---|---|---|
| Motion | follows the summon's real bones as it plays | the summon's motion, copied once into animation clips in your mod folder |
| Camera and big moves (fly-by, growing and shrinking) | the summon's own | the summon's own by default (`staging = "donor"`), or curves you write |
| Engine | the Dream World IX engine bundle, with the Steam effect plugin | stock Memoria |
| Closeness to the original | closest | the body moves as in the original; its travel comes from the staging |

## Provenance, one more time

Anything exported from a stock summon stays on your machine. Your own model, and what
`summon-import` and `summon-deploy` make from it, goes into your own mod folder. On the overlay lane
that folder also holds motion clips taken from the stock summon.

## Command map

| step | command |
|---|---|
| rig only (to skin) | `summon-rig-ref` |
| rig, mesh and clips (to see the motion) | `summon-export` |
| check the `[[summon]]` block | `ff9mapkit lint` or `ff9mapkit build` |
| bring your model back | `summon-import` |
| deploy, and switch on the hybrid lane | `summon-deploy [--arm]` |
| make an ability cast it | `vfx1` on the ability ([BATTLE_DESIGN.md](../BATTLE_DESIGN.md)) |
