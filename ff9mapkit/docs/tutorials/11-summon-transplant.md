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
ff9mapkit summon-rig-ref 227 --rest clip0 --out "$env:LOCALAPPDATA\ff9mapkit\summons\bahamut_rig.glb"
```

This is a **skeleton only**, with bones named `bone000`, `bone001` and so on. It is the armature you
skin your mesh onto. Don't leave out `--rest clip0`: without it, every bone lies on one straight line,
and you can't model on that.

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
  receiving the summon's motion. `summon-import` refuses a renamed bone, a gap in the numbering or a
  second root. It does **not** notice a bone you moved to another parent, so don't move one.
- **Smooth weights are fine.** The stock creature uses one bone per vertex. Your mesh doesn't have to.
- **The pose you skin in is the pose your mesh looks whole in.** `--rest clip0` gives you the rig in the
  first frame of the summon's first clip. `bahamut_full.glb` shows the same pose at the start of its
  `clip0` animation. Build your mesh around the bones in that pose, and skin it there.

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
leaves empty. If you leave the option out, the kit takes the first free one, starting with `80`, `84` and
`91`. Set it yourself: a later deploy without it can take another number, and your ability would still
point at the old one.

It takes a Blender `.glb` or `.gltf`, or a ready `.fbx`. It checks the bone names and the single root,
then writes your model into the mod folder, at `Models/<type>/<id>/<id>.fbx`. The overlay lane also
exports the summon's motion as animation clips and writes the files that list them.

- Add `--dry-run` to write into
  `%LOCALAPPDATA%\ff9mapkit\summons\m2_import_stage\<mod folder>` and leave the live mod folder
  alone.
- Every deploy writes `revert_summon_<id>.py` into the mod folder's `.summon-revert\` folder. Run it
  with Python to undo the summon (the ability in step 4 is undone separately). If you deployed the same `id` several times, it takes you back to
  before the first of them. It needs the kit installed.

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
`hide_meshes` to hide it. The same section of FORMAT.md lists Bahamut's seven keys, and you need all
seven. The kit has no list for other summons.

`ff9mapkit lint` and `ff9mapkit build` check this block and catch a wrong lane, an unknown donor or a
missing model file. They don't deploy the summon. `summon-import` (step 3) and `summon-deploy`
(step 5) do that. Both can read the block with `--from-toml your_field.toml`, but `summon-import` still
needs the model file on its command line.

Last, make an ability cast your summon. Add this to the same `.field.toml`:

```toml
[[battle_action]]
action = "Bahamut"   # the ability's name
vfx1 = 84            # the block's private_ef
vfx2 = 84
```

Set both numbers. The game plays `vfx2` for the short version it often picks after a summon's first
cast. It also plays `vfx2` when an ability that can hit one or many is aimed at a single target. With
only `vfx1` set, those casts still show the old effect.

This changes the ability for everyone who has it. Deploy the field so the change reaches the game:

```powershell
ff9mapkit deploy my_field.toml --id N --apply
```

`N` is your field's id. The game reads the ability table when it starts, so the change shows after the
relaunch in step 5. The other things you can change on an ability are in
[BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

If you undo the summon later, take this block out and deploy the field again. Otherwise the ability
still points at the effect you removed.

## 5. Arm the hybrid lane (hybrid only) and cast

```powershell
ff9mapkit summon-deploy --from-toml my_field.toml --arm
```

Step 3 and this step each deploy the model. If you ran step 3, first copy the `id` and `name` it
printed into the `[[summon]]` block. Otherwise this step makes a second copy at the next free id.

`--arm` switches the hybrid lane on in `Memoria.ini`, in a `[SfxHybrid]` section. It backs the file up
first and prints what changed. The revert script puts that section back and leaves the rest of
`Memoria.ini` as it is. Arming refuses if your engine doesn't have the hybrid feature, or if your
game's `FF9SpecialEffectPlugin.dll` isn't the Steam build. In either case, use the overlay lane.
Without `--arm`, the command deploys the model and prints the section for you to read.

On the overlay lane, run the same command without `--arm`. There is nothing to switch on.

**Relaunch the game once**, on either lane: a new model id and the `[SfxHybrid]` section are both read
at launch. After that, later changes to the model or its motion show on the next cast, with no
relaunch. Cast the ability.

**What you should see:** on the hybrid lane, your model flying the summon's own cast, under its camera.
On the overlay lane, the summon's camera and timing play, but your model stays in one place in the
arena. It still plays the summon's own clips there, one after another.

To make it travel, turn or change size on the overlay lane, add a `[summon.staging]` table to the block.
This one brings the model down from above over three seconds:

```toml
[summon.staging]
anchor = "world"              # measure from the middle of the arena
end    = 0                    # stay until the clips and the moves are both done

[[summon.staging.move]]
duration = 45                 # 15 is one second at the game's normal battle speed
from = [0, 800, 0]
to   = [0, 0, 0]
```

- `move` is needed. Without a `turn` table the model stays upright, facing the same way throughout. To turn
  it, add `[[summon.staging.turn]]` rows. `[0, 180, 180]` is upright, so start from there.
- The model keeps playing the summon's own clips. To choose them yourself, add a
  `[[summon.staging.play]]` row for each one, in order. The clips are named by number: `clip = "0"`,
  `clip = "1"` and so on. `clip0` in `bahamut_full.glb` is `"0"` here. A name the summon doesn't have
  is refused.

More on these tables: [SUMMONS.md](../SUMMONS.md#move-your-model-during-a-stock-summons-cast-overlay-lane).

## Design-risk flag — read before you invest hours in skinning

A model can follow every bone perfectly and still look wrong, because its shape doesn't suit the
motion. A boxy vehicle looks odd bending like a dragon, and so does a two-legged figure on a
four-legged walk. The kit can't judge that for you. Before you finish the art, play through every clip
in `bahamut_full.glb` and picture your model in each one.

## Lane choice, at a glance

| | hybrid (default) | overlay |
|---|---|---|
| Motion | follows the summon's real bones as it plays | the summon's motion, copied once into animation clips in your mod folder |
| Camera and timing | the summon's own | the summon's own |
| Big moves (fly-by, growing and shrinking) | the summon's own | none by default: your model stays in one place. A `[summon.staging]` table moves it (step 5) |
| Engine | the Dream World IX engine bundle, with the Steam effect plugin | stock Memoria |
| Closeness to the original | closest | the body moves as in the original; it only travels if you add a `[summon.staging]` table |

## Provenance, one more time

Anything exported from a stock summon stays on your machine. Your own model, and what
`summon-import` and `summon-deploy` make from it, goes into your own mod folder. On the overlay lane
that folder also holds motion clips taken from the stock summon.

## Command map

| step | command |
|---|---|
| rig only (to skin) | `summon-rig-ref --rest clip0` |
| rig, mesh and clips (to see the motion) | `summon-export` |
| check the `[[summon]]` block | `ff9mapkit lint` or `ff9mapkit build` |
| bring your model back | `summon-import` |
| deploy, and switch on the hybrid lane | `summon-deploy [--arm]` |
| make an ability cast it | `vfx1` and `vfx2` in a `[[battle_action]]` block, then `ff9mapkit deploy` |
