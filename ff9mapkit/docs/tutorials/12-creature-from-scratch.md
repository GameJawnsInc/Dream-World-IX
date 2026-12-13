# 12 — Create a creature from scratch

```toml
[tutorial]
track = "D"
goal = "An original mesh, rig, and animset on a minted id, placed as an NPC."
requires = ["game", "assets"]
```

Author a **wholly-original creature** — its mesh, rig, weights, texture, and animation all yours,
zero FF9-derived bytes — and place it in a field as a talking, idling NPC. All of it runs on
**stock Memoria** (loose-FBX loader + loose `.anim` clips + DictionaryPatch registrations).

The worked example is [`examples/boletta/`](../../examples/boletta/) — Boletta, a knee-high
mushroom sprite, in-game proven. This page walks her pipeline; the same steps carry any creature.

> **This tutorial is mostly command-line.** Building a model from Python, minting it, and authoring its
> animset run in a terminal ([CLI.md](../CLI.md)). Placing the finished creature is ordinary
> Workspace work: an NPC in the Editor whose **Model** (under **Advanced options**) is the mint's
> id, `6300`. (The minted name is not accepted there; the id is.)

**Prerequisites:** a repo checkout (the Boletta example is not in the installed package) and
the kit set up with UnityPy. If you'd rather sculpt in Blender than write
geometry in Python, see the alternative in §6 — the mint + animset steps are identical.

## 1. Build the model as data

A model is just the kit's Model struct: bones, one mesh (verts / normals / per-vertex UVs /
triangles / weights), a material, a texture image. `make_creature.py` generates Boletta's
procedurally and hands the struct to the same emitter every model edit uses:

```powershell
py ff9mapkit/examples/boletta/make_creature.py        # paths from a repo checkout's root
```

Rules that apply to **any** from-scratch model (all encoded in the example's comments):

- **Model space is the engine's:** Y-DOWN (ground at `y=0`, head at the most-negative `y`),
  FF9 units — a knee-high critter is ~300 tall, adult characters ~400-500.
- **Bones are `bone000…boneNNN`** with `bone000` the root, authored at rest; ≤4 weights per
  vertex. Animations bind by these names.
- **One merged mesh.** A tiny standalone renderer can be one-shot disabled by the field's
  character-show pass — fold every part into a single mesh.
- **Calibrate, don't assume.** Triangle winding is measured from a real model
  (`calibrate_winding`; FF9's cutout materials can cull backfaces), and texture-V orientation is
  checked by eye: the struct's `v=0` is the image **bottom**, so a strip's image-top rows must map
  to the model's top.
- **Look before you deploy.** `preview.render_model(struct)` software-renders the struct — the
  example writes `boletta_preview_*.png`. If the previewer shows it, the geometry, UVs, and
  texture are coherent; what remains for the game is the FBX import and skinning.

The emitter (`emit_skinned_fbx`) self-validates against a port of the engine's FBX tokenizer — a
malformed FBX cannot reach disk.

## 2. Mint the model id

The creature ships as a `[[mint]]` with the `fbx=` form — a brand-new GEO id (band ≥ 6000) with a
novel name whose GROUP sets the model type and path:

```toml
[[mint]]
id = 6300
name = "GEO_NPC_F1_M300"
fbx = "creature/6300.fbx"     # the generator's output; adjacent PNGs ship automatically
```

Deploy the field once now, so the mod folder has the mint's `3DModel` line (step 3's script adds
the line itself if it is missing, so this mainly lets you see the model early):

```powershell
ff9mapkit deploy ff9mapkit/examples/boletta/boletta.field.toml --id 4003 --apply
```

## 3. Author its animset

Field NPCs need at least a `stand` clip. `make_creature_anims.py` builds Boletta's idle from
curves (`new_clip`) and mints it onto her id (`deploy_new_anim`):

```powershell
py ff9mapkit/examples/boletta/make_creature_anims.py "C:\...\FINAL FANTASY IX\FF9CustomMap"
# -> clip ANH_NPC_F1_M300_IDLE key 60000
```

The key is the first free one in that mod folder, so yours may differ (the example's own field
file says 60001, the key it got on the machine it was made on). Note the number it prints: step 4
uses it.

What the kit handles for you, and why it matters:

- **Field anim keys are 16-bit** end to end (.eb args + engine actor slots are u16) — keys mint in
  the **60000–65535** band. A larger key silently truncates and the clip never attaches.
- **The whole skeleton gets keyed**: unkeyed bones are filled with static rest-pose channels, like
  every real FF9 clip. (Playback only resets keyed bones, and the engine composes its head-focus
  look offset onto the neck every frame — an unkeyed neck accumulates it into a spinning head.)
- **Position curves replace `localPosition`** — carry the bone's rest offset in the curve.
- The clip lands in `Animations/<mintId>/<key>.anim` and registers via a `3DModelAnimation` line.

## 4. Place it

```toml
[[npc]]
name = "Boletta"
model = 6300
pos = [-220, -350]
speaker = "Boletta"           # the dialogue-window name tag (`name` is only the object name)
dialogue = "Grew here all by myself!"
anims = { stand = 60000 }     # the key step 3 printed
```

Redeploy, **relaunch** (new `3DModel` + anim keys register at startup), ~ → warp to the field.

## 5. Redeploys keep your anim registration

The deploy reverts the slot's prior deploy before applying the new one, but its revert/re-apply
now touches **only** the DictionaryPatch lines that deploy owns (this field's `FieldScene`, its minted
`3DModel` ids, its own `3DModelAnimation` keys) — matched by exact id/key. A clip you registered
**between** deploys (step 3's script, or `model-anim-new`) is foreign to the field build, so it's preserved
across redeploys; you don't need to re-run step 3 each time. (It stays idempotent if you do: same clip
name → same key.) If you ever see the creature frozen in rest pose after a relaunch, check that its
`3DModelAnimation <key>` line is still in the mod folder's DictionaryPatch.

## 6. Blender instead of Python

Prefer sculpting? This replaces step 1:

1. Export a model as a starting skeleton: `ff9mapkit model-gltf GEO_MAIN_F0_VIV --out start.glb`.
   Its bones are labeled (`bone012_R_hand`); `--plain-bones` gives raw `bone012` names. Either
   round-trips.
2. Replace the geometry in Blender, keep the armature, and export a `.glb`.
3. Convert it at the mint's id: `ff9mapkit model-import yours.glb --like GEO_MAIN_F0_VIV --id 6300
   --deploy <a scratch folder>`. `--like` names the model whose rig you started from (6300 is not
   one of the game's ids, so it can't be worked out). It writes `6300.fbx` under
   `Models/<type>/6300/` in that folder.
4. Point step 2's `[[mint]] fbx =` at that `6300.fbx`. Steps 3 and 4 are unchanged.

`model-anim-new` (new clips from a Blender action) works on the game's own models, not on a mint;
for a mint, author clips the step-3 way.

## Troubleshooting

| Symptom | Meaning |
|---|---|
| invisible + field hiccup | the FBX import was rejected — check `Memoria.log` (game root) for the importer exception |
| visible but frozen in rest pose | the clip didn't attach — anim key unregistered (see §5) or not 16-bit |
| only the head moves (spins) | no clip is sampling the skeleton — same as frozen, plus head-focus feedback |
| distorted / exploded geometry | skinning: weights reference wrong bone numbers, or verts not authored in rest space |
| renders in preview, invisible in game | winding/culling — re-check `calibrate_winding` ran against a real install |
